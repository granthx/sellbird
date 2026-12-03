"""Final Offline Acceptance Test Runner (Assignment Section 8).

Executes all 8 mandatory local-AI sales workflows end-to-end with a hard
network-isolation guard that blocks ANY outbound non-loopback TCP socket
connection, proving that 100% of AI inference runs locally via Ollama +
Sentence-Transformers over SQLite with $0.00 external cost.

Workflows verified:
1. Business profile generation from locally stored company information.
2. Product-specific ICP generation (across 2 distinct products).
3. Prospect research from previously downloaded / locally stored data.
4. Buying-signal classification.
5. Problem statement generation.
6. Personalised email generation.
7. Prospect scoring & prioritisation.
8. Reply classification using sample conversations.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sellbird.local_ai.hardware import detect_hardware
from sellbird.local_ai.ollama_client import LocalOllamaClient
from sellbird.local_ai.policy import enforce_zero_telemetry_env
from sellbird.local_ai.repository import LocalSalesRepository
from sellbird.local_ai.seed_data import load_seed_dataset
from sellbird.local_ai.workflows import LocalSalesWorkflowEngine

_ORIG_CREATE_CONN = socket.create_connection
_ORIG_SOCKET_CONNECT = socket.socket.connect


def _is_loopback(host: str) -> bool:
    h = str(host or "").strip().lower()
    return h in ("localhost", "127.0.0.1", "::1", "::ffff:127.0.0.1", "")


def install_offline_socket_guard() -> None:
    """Block every outbound non-loopback TCP connection inside this process."""

    def guarded_create_connection(address, *args, **kwargs):
        host = address[0] if isinstance(address, tuple) and address else ""
        if not _is_loopback(host):
            raise RuntimeError(
                f"OFFLINE ACCEPTANCE VIOLATION: Attempted external network connection to {address!r}"
            )
        return _ORIG_CREATE_CONN(address, *args, **kwargs)

    def guarded_connect(self, address):
        if isinstance(address, tuple) and address:
            host = address[0]
            if not _is_loopback(host):
                raise RuntimeError(
                    f"OFFLINE ACCEPTANCE VIOLATION: Attempted external socket connect to {address!r}"
                )
        return _ORIG_SOCKET_CONNECT(self, address)

    socket.create_connection = guarded_create_connection  # type: ignore[assignment]
    socket.socket.connect = guarded_connect  # type: ignore[method-assign]


async def run_acceptance(model: str, db_path: str, evidence_out: Path) -> int:
    enforce_zero_telemetry_env()
    os.environ["HARVEY_STRICT_OFFLINE"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"

    # Install strict non-loopback socket blocker BEFORE running any AI workflow
    install_offline_socket_guard()

    t_start = time.perf_counter()
    repo = LocalSalesRepository(db_path=db_path)
    await load_seed_dataset(repo)

    ollama = LocalOllamaClient(model=model, db_logger=repo.log_inference)
    health = await ollama.check_health(model)
    if not health["available"] or not health["active_model_installed"]:
        print(f"[ERROR] Local Ollama not ready: {health['error']}")
        print(f"Hint: {health['recovery_hint']}")
        return 1

    engine = LocalSalesWorkflowEngine(repo=repo, ollama=ollama)
    hw = detect_hardware().to_dict()

    print("=" * 72)
    print(f"FINAL OFFLINE ACCEPTANCE TEST — Local Model: {model}")
    print(f"Socket Guard: ACTIVE (all non-loopback outbound TCP connections blocked)")
    print("=" * 72)

    evidence: dict = {
        "tested_at_utc": datetime.now(timezone.utc).isoformat(),
        "offline_socket_guard": True,
        "local_endpoint": ollama.base_url,
        "model": model,
        "hardware": {
            "cpu": hw["cpu_model"],
            "ram_total_gb": hw["ram_total_gb"],
            "has_dedicated_gpu": hw["has_dedicated_gpu"],
            "recommended_profile": hw["recommended_profile"],
            "recommended_model": hw["recommended_model"],
        },
        "workflows": {},
    }

    # 1. Business profile generation
    print("[1/8] Business profile generation from locally stored company info...")
    r1 = await engine.run_business_profile_generation()
    assert r1["status"] == "completed" and r1["generated_profile"]["summary"], "Workflow 1 failed"
    evidence["workflows"]["1_business_profile"] = r1["generated_profile"]
    print(f"      PASS -> {r1['generated_profile']['summary'][:110]}...")

    # 2. Product-specific ICP generation (both products!)
    print("[2/8] Product-specific ICP generation (Product A: FlowPilot CI & Product B: ShieldGrid)...")
    r2a = await engine.run_product_icp_generation("prod_flowpilot")
    r2b = await engine.run_product_icp_generation("prod_shieldgrid")
    assert r2a["status"] == "completed" and r2b["status"] == "completed", "Workflow 2 failed"
    evidence["workflows"]["2_product_icp_flowpilot"] = r2a["icp_data"]
    evidence["workflows"]["2_product_icp_shieldgrid"] = r2b["icp_data"]
    print(f"      PASS -> FlowPilot ICP titles: {r2a['icp_data']['decision_maker_titles'][:3]}")
    print(f"      PASS -> ShieldGrid ICP titles: {r2b['icp_data']['decision_maker_titles'][:3]}")

    # 3-7. Full Prospect Pipeline (Meridian Pay for FlowPilot CI)
    print("[3/8] Prospect research from locally stored documents (Meridian Pay)...")
    r3 = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="research")
    assert r3["status"] == "completed" and r3["research_brief"]["company_overview"], "Workflow 3 failed"
    evidence["workflows"]["3_prospect_research"] = r3["research_brief"]
    print(f"      PASS -> Overview: {r3['research_brief']['company_overview'][:100]}...")

    print("[4/8] Buying-signal classification (Meridian Pay x FlowPilot CI)...")
    r4 = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="signals")
    assert r4["status"] == "completed" and len(r4["buying_signals"]) >= 1, "Workflow 4 failed"
    evidence["workflows"]["4_buying_signals"] = r4["buying_signals"]
    print(f"      PASS -> {len(r4['buying_signals'])} signals classified (top: {r4['buying_signals'][0]['label']})")

    print("[5/8] Problem statement generation (Meridian Pay x FlowPilot CI)...")
    r5 = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="problem_statement")
    assert r5["status"] == "completed" and r5["problem_statement"]["headline"], "Workflow 5 failed"
    evidence["workflows"]["5_problem_statement"] = r5["problem_statement"]
    print(f"      PASS -> {r5['problem_statement']['headline']}")

    print("[7/8] Hybrid prospect scoring & prioritisation (Meridian Pay vs Out-of-ICP Bakery)...")
    r7_hot = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="score")
    r7_cold = await engine.run_prospect_workflow("prod_flowpilot", "prosp_oakridge", step="score")
    assert r7_hot["status"] == "completed" and r7_cold["status"] == "completed", "Workflow 7 failed"
    assert r7_hot["score_result"]["score_total"] > r7_cold["score_result"]["score_total"], "Scoring rank check failed"
    evidence["workflows"]["7_prospect_scoring"] = {
        "meridian_pay_flowpilot": r7_hot["score_result"],
        "oakridge_bakery_flowpilot": r7_cold["score_result"],
    }
    print(
        f"      PASS -> Meridian Pay: {r7_hot['score_result']['score_total']}/100 ({r7_hot['score_result']['priority_tier']}) "
        f"vs Oakridge Bakery: {r7_cold['score_result']['score_total']}/100 ({r7_cold['score_result']['priority_tier']})"
    )

    print("[6/8] Personalised email generation (Meridian Pay x FlowPilot CI)...")
    r6 = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="email")
    assert r6["status"] == "completed" and r6["outreach_draft"]["body"], "Workflow 6 failed"
    evidence["workflows"]["6_personalised_email"] = {
        "subject": r6["outreach_draft"]["subject"],
        "body": r6["outreach_draft"]["body"],
        "evidence_citations": r6["outreach_draft"]["evidence_citations"],
        "model_used": r6["outreach_draft"]["model_used"],
    }
    print(f"      PASS -> Subject: {r6['outreach_draft']['subject']}")

    # 8. Reply classification using sample conversations
    print("[8/8] Reply classification using sample conversations...")
    r8a = await engine.run_reply_classification("conv_meridian_interested")
    r8b = await engine.run_reply_classification("conv_carepulse_objection")
    r8c = await engine.run_reply_classification("conv_oakridge_not_interested")
    assert r8a["status"] == "completed" and r8b["status"] == "completed" and r8c["status"] == "completed"
    evidence["workflows"]["8_reply_classification"] = {
        "meridian_interested": r8a["classification"],
        "carepulse_objection": r8b["classification"],
        "oakridge_not_interested": r8c["classification"],
    }
    print(f"      PASS -> Meridian: {r8a['classification']['classified_intent']} | CarePulse: {r8b['classification']['classified_intent']} | Oakridge: {r8c['classification']['classified_intent']}")

    summary = await repo.get_inference_summary()
    logs = await repo.list_inference_logs(limit=50)
    elapsed = round(time.perf_counter() - t_start, 2)

    evidence["inference_summary"] = summary
    evidence["inference_logs"] = logs
    evidence["total_elapsed_seconds"] = elapsed

    assert summary["external_llm_calls"] == 0, "External LLM call detected!"
    assert summary["total_cost_usd"] == 0.0, "Non-zero cost detected!"
    assert summary["ok_calls"] >= 10, "Expected at least 10 local LLM calls!"

    evidence_out.parent.mkdir(parents=True, exist_ok=True)
    evidence_out.write_text(json.dumps(evidence, indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 72)
    print(f"ALL 8 OFFLINE LOCAL-AI WORKFLOWS PASSED IN {elapsed}s!")
    print(f"Local Ollama Calls: {summary['ok_calls']} | External LLM Calls: {summary['external_llm_calls']} | Total Cost: $0.00")
    print(f"Evidence saved to: {evidence_out}")
    print("=" * 72)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 100% Offline Acceptance Test for Harvey Local AI Sales Agent")
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "qwen3:4b"))
    parser.add_argument("--db", default=str(ROOT / "data" / "offline_acceptance.db"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "offline_acceptance_evidence.json"))
    args = parser.parse_args()
    return asyncio.run(run_acceptance(args.model, args.db, Path(args.out)))


if __name__ == "__main__":
    raise SystemExit(main())
