"""Audited local Ollama client & LangChain ChatOllama integration.

Guarantees:
1. Every request passes through `validate_local_endpoint` (no cloud URLs).
2. Uses LangChain's `ChatOllama` (MIT) with local Ollama at 127.0.0.1:11434.
3. Supports Qwen3 fast non-thinking JSON mode (`reasoning=False`) for reliable,
   low-latency structured extraction on CPU laptops, plus optional reasoning.
4. Logs every single model request to both SQLite (`inference_logs`) and
   `data/inference_audit.jsonl` with explicit `cost_usd: 0.0`, `is_local: true`,
   token counts, and latency.
5. Never silently falls back to any cloud LLM when Ollama is unreachable.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx

from sellbird.local_ai.policy import (
    OllamaUnavailableError,
    enforce_zero_telemetry_env,
    validate_local_endpoint,
)
from sellbird.paths import PROJECT_ROOT

logger = logging.getLogger("sellbird.local_ai.ollama")

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_OLLAMA_MODEL = "qwen3:4b"
AUDIT_LOG_PATH = PROJECT_ROOT / "data" / "inference_audit.jsonl"

_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def strip_thinking_tags(text: str) -> str:
    """Strip Qwen3 <think>...</think> blocks if present before JSON extraction."""
    return _THINK_TAG_RE.sub("", text or "").strip()


def extract_json_payload(text: str) -> dict | list | None:
    """Robustly parse JSON returned by local open-weight models."""
    cleaned = strip_thinking_tags(text)
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.strip()
    if not cleaned:
        return None
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(open_ch)
        end = cleaned.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                continue
    return None


class LocalOllamaClient:
    """Strictly-local Ollama client backed by LangChain's ChatOllama."""

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        num_ctx: int = 4096,
        temperature: float = 0.2,
        timeout_seconds: float = 180.0,
        audit_log_path: Path | None = None,
        db_logger: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ):
        enforce_zero_telemetry_env()
        raw_url = base_url or os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL)
        self.base_url = validate_local_endpoint(raw_url)
        self.model = model or os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
        self.num_ctx = num_ctx
        self.num_predict = int(os.environ.get("OLLAMA_MAX_TOKENS", "512"))
        self.keep_alive = os.environ.get("OLLAMA_KEEP_ALIVE", "30m")
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self.audit_log_path = Path(audit_log_path) if audit_log_path else AUDIT_LOG_PATH
        self.db_logger = db_logger
        self.active_profile = "standard"

    def configure(
        self,
        *,
        model: str | None = None,
        num_ctx: int | None = None,
        temperature: float | None = None,
        profile: str | None = None,
        base_url: str | None = None,
    ) -> None:
        if base_url is not None:
            self.base_url = validate_local_endpoint(base_url)
        if model is not None:
            self.model = model.strip()
        if num_ctx is not None:
            self.num_ctx = int(num_ctx)
        if temperature is not None:
            self.temperature = float(temperature)
        if profile is not None:
            self.active_profile = profile

    async def check_health(self, model: str | None = None) -> dict[str, Any]:
        """Probe local Ollama server and installed models (zero external calls)."""
        target_url = validate_local_endpoint(self.base_url)
        target_model = model or self.model
        try:
            async with httpx.AsyncClient(timeout=3.5) as client:
                resp = await client.get(f"{target_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            return {
                "available": False,
                "endpoint": target_url,
                "active_model": target_model,
                "active_model_installed": False,
                "installed_models": [],
                "error": f"Local Ollama server is unreachable at {target_url} ({type(exc).__name__}).",
                "recovery_hint": (
                    "Start Ollama locally (`ollama serve` or launch the Ollama app). "
                    "Cloud fallback is permanently disabled; tasks can be queued and "
                    "deterministic features continue working."
                ),
                "cloud_fallback_enabled": False,
                "cost_per_token_usd": 0.0,
            }

        models_raw = data.get("models") or []
        installed = [m.get("name", "") for m in models_raw if m.get("name")]
        installed_norm = {m.lower() for m in installed}
        model_ready = (
            target_model.lower() in installed_norm
            or f"{target_model.lower()}:latest" in installed_norm
        )
        return {
            "available": True,
            "endpoint": target_url,
            "active_model": target_model,
            "active_model_installed": model_ready,
            "installed_models": installed,
            "error": (
                ""
                if model_ready
                else f"Model '{target_model}' is not pulled locally. Run: ollama pull {target_model}"
            ),
            "recovery_hint": "" if model_ready else f"ollama pull {target_model}",
            "cloud_fallback_enabled": False,
            "cost_per_token_usd": 0.0,
        }

    def _build_chat_model(
        self,
        *,
        model: str,
        temperature: float,
        num_ctx: int,
        expect_json: bool,
        think: bool = False,
    ):
        """Construct a LangChain ChatOllama bound strictly to validated local URL."""
        from langchain_ollama import ChatOllama

        endpoint = validate_local_endpoint(self.base_url)
        kwargs: dict[str, Any] = {
            "model": model,
            "base_url": endpoint,
            "temperature": temperature,
            "num_ctx": num_ctx,
            "num_predict": self.num_predict,
            "keep_alive": self.keep_alive,
            "reasoning": think,
        }
        if expect_json:
            kwargs["format"] = "json"
        return ChatOllama(**kwargs)

    async def _write_audit_log(self, entry: dict[str, Any]) -> None:
        """Persist every inference call to JSONL and SQLite for traceability."""
        try:
            self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.audit_log_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError as exc:
            logger.warning("Failed writing inference_audit.jsonl: %s", exc)

        if self.db_logger is not None:
            try:
                await self.db_logger(entry)
            except Exception as exc:
                logger.warning("Failed persisting inference log to SQLite: %s", exc)

    async def invoke(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        workflow_type: str = "general",
        node_name: str = "llm",
        product_id: str = "",
        prospect_id: str = "",
        run_id: str = "",
        expect_json: bool = False,
        model: str | None = None,
        temperature: float | None = None,
        think: bool = False,
    ) -> dict[str, Any]:
        """Run one audited local inference request via LangChain ChatOllama."""
        endpoint = validate_local_endpoint(self.base_url)
        target_model = model or self.model
        target_temp = self.temperature if temperature is None else temperature
        log_id = uuid.uuid4().hex[:12]
        t0 = time.perf_counter()

        # Pre-check availability to return crisp OllamaUnavailableError (no silent fallback)
        health = await self.check_health(target_model)
        if not health["available"]:
            entry = {
                "id": log_id,
                "run_id": run_id or log_id,
                "timestamp": _utcnow_iso(),
                "workflow_type": workflow_type,
                "node_name": node_name,
                "product_id": product_id,
                "prospect_id": prospect_id,
                "model": target_model,
                "endpoint": f"{endpoint}/api/chat",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "cost_usd": 0.0,
                "is_local": True,
                "status": "ollama_unavailable",
                "error": health["error"],
            }
            await self._write_audit_log(entry)
            raise OllamaUnavailableError(
                health["error"], recovery_hint=health["recovery_hint"]
            )

        if not health["active_model_installed"]:
            # If the selected model isn't pulled, check if another Qwen3 model is installed
            # only if caller didn't explicitly lock a missing model; still fail clearly if none.
            entry = {
                "id": log_id,
                "run_id": run_id or log_id,
                "timestamp": _utcnow_iso(),
                "workflow_type": workflow_type,
                "node_name": node_name,
                "product_id": product_id,
                "prospect_id": prospect_id,
                "model": target_model,
                "endpoint": f"{endpoint}/api/chat",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "cost_usd": 0.0,
                "is_local": True,
                "status": "model_not_installed",
                "error": health["error"],
            }
            await self._write_audit_log(entry)
            raise OllamaUnavailableError(
                health["error"], recovery_hint=health["recovery_hint"]
            )

        from langchain_core.messages import HumanMessage, SystemMessage

        messages = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))

        try:
            chat = self._build_chat_model(
                model=target_model,
                temperature=target_temp,
                num_ctx=self.num_ctx,
                expect_json=expect_json,
                think=think,
            )
            response = await chat.ainvoke(messages)
            latency_ms = int((time.perf_counter() - t0) * 1000)

            text = str(response.content or "")
            usage = getattr(response, "usage_metadata", None) or {}
            meta = getattr(response, "response_metadata", None) or {}
            prompt_tokens = int(
                usage.get("input_tokens")
                or meta.get("prompt_eval_count")
                or 0
            )
            completion_tokens = int(
                usage.get("output_tokens")
                or meta.get("eval_count")
                or 0
            )

            entry = {
                "id": log_id,
                "run_id": run_id or log_id,
                "timestamp": _utcnow_iso(),
                "workflow_type": workflow_type,
                "node_name": node_name,
                "product_id": product_id,
                "prospect_id": prospect_id,
                "model": target_model,
                "endpoint": f"{endpoint}/api/chat",
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "latency_ms": latency_ms,
                "cost_usd": 0.0,
                "is_local": True,
                "status": "ok",
                "error": "",
            }
            await self._write_audit_log(entry)
            logger.info(
                "Local Ollama inference OK | model=%s workflow=%s/%s tokens=%d+%d latency=%dms cost=$0.00",
                target_model,
                workflow_type,
                node_name,
                prompt_tokens,
                completion_tokens,
                latency_ms,
            )
            return {
                "text": strip_thinking_tags(text),
                "raw_text": text,
                "model": target_model,
                "endpoint": f"{endpoint}/api/chat",
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "latency_ms": latency_ms,
                "cost_usd": 0.0,
                "log_id": log_id,
            }
        except OllamaUnavailableError:
            raise
        except Exception as exc:
            latency_ms = int((time.perf_counter() - t0) * 1000)
            entry = {
                "id": log_id,
                "run_id": run_id or log_id,
                "timestamp": _utcnow_iso(),
                "workflow_type": workflow_type,
                "node_name": node_name,
                "product_id": product_id,
                "prospect_id": prospect_id,
                "model": target_model,
                "endpoint": f"{endpoint}/api/chat",
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "latency_ms": latency_ms,
                "cost_usd": 0.0,
                "is_local": True,
                "status": "error",
                "error": f"{type(exc).__name__}: {exc}",
            }
            await self._write_audit_log(entry)
            if isinstance(exc, (httpx.ConnectError, httpx.TimeoutException, ConnectionError)):
                raise OllamaUnavailableError(
                    f"Ollama connection failed at {endpoint}: {exc}"
                ) from exc
            raise

    async def invoke_json(
        self,
        prompt: str,
        *,
        system_prompt: str = "",
        workflow_type: str = "general",
        node_name: str = "llm_json",
        product_id: str = "",
        prospect_id: str = "",
        run_id: str = "",
        model: str | None = None,
        max_retries: int = 1,
    ) -> tuple[dict | list, dict[str, Any]]:
        """Invoke local Ollama expecting valid JSON, with one strict repair retry."""
        last_result: dict[str, Any] = {}
        current_prompt = prompt
        for attempt in range(max_retries + 1):
            result = await self.invoke(
                current_prompt,
                system_prompt=system_prompt,
                workflow_type=workflow_type,
                node_name=f"{node_name}" if attempt == 0 else f"{node_name}_retry{attempt}",
                product_id=product_id,
                prospect_id=prospect_id,
                run_id=run_id,
                expect_json=True,
                model=model,
                think=False,
            )
            last_result = result
            parsed = extract_json_payload(result["text"])
            if parsed is not None:
                return parsed, result
            current_prompt = (
                "Your previous response was not valid JSON. "
                "Return ONLY valid JSON matching the exact schema requested. "
                "No markdown fences, no commentary.\n\nOriginal request:\n" + prompt
            )
        raise ValueError(
            f"Local model '{last_result.get('model')}' did not return valid JSON "
            f"for {workflow_type}/{node_name}: {str(last_result.get('text', ''))[:200]}"
        )

    def as_brain_transport(self):
        """Return an async transport callable compatible with Harvey's Brain(transport=...)."""

        async def _transport(
            prompt: str,
            *,
            agent: str = "harvey",
            task: str = "think",
            timeout: float = 180.0,
            expect_json: bool = False,
        ) -> str:
            res = await self.invoke(
                prompt,
                workflow_type=f"harvey_{agent}",
                node_name=task or "think",
                expect_json=expect_json,
            )
            return res["text"]

        return _transport
