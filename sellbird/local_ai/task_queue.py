"""Persistent SQLite AI task queue processor for Ollama outage recovery.

When Ollama is unavailable, workflows enqueue deferred jobs into `ai_task_queue`
instead of failing silently or calling cloud APIs. Once Ollama is back online,
`process_pending_tasks()` drains the queue sequentially with full audit logs.
"""

from __future__ import annotations

import logging
from typing import Any

from sellbird.local_ai.ollama_client import LocalOllamaClient
from sellbird.local_ai.policy import OllamaUnavailableError
from sellbird.local_ai.repository import LocalSalesRepository
from sellbird.local_ai.workflows import LocalSalesWorkflowEngine

logger = logging.getLogger("sellbird.local_ai.task_queue")


class TaskQueueProcessor:
    """Drains deferred local AI jobs from SQLite once Ollama is healthy."""

    def __init__(
        self,
        repo: LocalSalesRepository,
        ollama: LocalOllamaClient,
        engine: LocalSalesWorkflowEngine,
    ):
        self.repo = repo
        self.ollama = ollama
        self.engine = engine

    async def process_pending(self, max_tasks: int = 20) -> dict[str, Any]:
        health = await self.ollama.check_health()
        if not health["available"] or not health["active_model_installed"]:
            pending = await self.repo.list_tasks(status="queued", limit=max_tasks)
            return {
                "ollama_ready": False,
                "processed": 0,
                "completed": 0,
                "failed": 0,
                "remaining_queued": len(pending),
                "error": health.get("error", "Ollama is still unavailable"),
                "recovery_hint": health.get("recovery_hint", ""),
            }

        pending = await self.repo.list_tasks(status="queued", limit=max_tasks)
        completed = 0
        failed = 0
        results: list[dict[str, Any]] = []

        for task in pending:
            tid = task["id"]
            wf = task["workflow_type"]
            await self.repo.update_task(tid, status="running", increment_attempts=True)
            try:
                if wf == "business_profile_generation":
                    res = await self.engine.run_business_profile_generation(
                        task.get("payload", {}).get("profile_id")
                    )
                elif wf == "product_icp_generation":
                    res = await self.engine.run_product_icp_generation(task["product_id"])
                elif wf.startswith("prospect_"):
                    step = task.get("payload", {}).get("step") or wf.replace("prospect_", "", 1)
                    res = await self.engine.run_prospect_workflow(
                        task["product_id"], task["prospect_id"], step=step
                    )
                elif wf == "reply_classification":
                    res = await self.engine.run_reply_classification(task["conversation_id"])
                else:
                    raise ValueError(f"Unsupported queued workflow type: {wf}")

                if res.get("status") == "queued_ollama_unavailable":
                    # Ollama went down mid-drain: put original task back to queued
                    await self.repo.update_task(
                        tid,
                        status="queued",
                        error_message=res.get("error") or res.get("ollama_error") or "Ollama unavailable",
                    )
                    break

                await self.repo.update_task(
                    tid,
                    status="completed",
                    result_summary=f"Completed via local Ollama ({res.get('model_used') or self.ollama.model})",
                )
                completed += 1
                results.append({"task_id": tid, "workflow_type": wf, "status": "completed"})
            except OllamaUnavailableError as exc:
                await self.repo.update_task(tid, status="queued", error_message=str(exc))
                break
            except Exception as exc:
                logger.exception("Queued task %s (%s) failed: %s", tid, wf, exc)
                await self.repo.update_task(tid, status="failed", error_message=str(exc))
                failed += 1
                results.append({"task_id": tid, "workflow_type": wf, "status": "failed", "error": str(exc)})

        remaining = await self.repo.list_tasks(status="queued", limit=100)
        return {
            "ollama_ready": True,
            "processed": completed + failed,
            "completed": completed,
            "failed": failed,
            "remaining_queued": len(remaining),
            "results": results,
        }
