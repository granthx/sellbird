"""Comprehensive test suite for Local Multi-Product Harvey AI Sales Agent.

Verifies:
- Zero-LLM-Cost guardrails (no OpenAI/Anthropic/Claude/Codex/Gemini/cloud URLs)
- Hardware detection and Standard vs High-Performance model recommendation logic
- Multi-product SQLite repository & per-product intelligence isolation
- Offline BeautifulSoup4 parsing & local embeddings
- Ollama outage failure handling (no cloud fallback, deterministic fallback + queue)
- FastAPI REST API endpoints
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from sellbird.config import BrainConfig
from sellbird.local_ai.api import create_app
from sellbird.local_ai.deterministic import (
    classify_reply_deterministic,
    classify_signals_deterministic,
    score_prospect_deterministic,
)
from sellbird.local_ai.hardware import GPUInfo, detect_hardware, recommend_for_specs
from sellbird.local_ai.ollama_client import LocalOllamaClient, extract_json_payload
from sellbird.local_ai.policy import (
    ZeroCostPolicyError,
    ZeroCostViolationError,
    assert_provider_allowed,
    validate_local_endpoint,
)
from sellbird.local_ai.repository import LocalSalesRepository
from sellbird.local_ai.seed_data import load_seed_dataset
from sellbird.local_ai.task_queue import TaskQueueProcessor
from sellbird.local_ai.web_collector import parse_html_with_bs4
from sellbird.local_ai.workflows import LocalSalesWorkflowEngine


# ── 1. Zero-LLM-Cost Policy Guardrails ───────────────────────────────────

def test_cloud_providers_are_blocked():
    assert assert_provider_allowed("ollama") == "ollama"
    for banned in ("claude", "codex", "openai", "anthropic", "gemini", "openrouter", "groq"):
        with pytest.raises(ZeroCostPolicyError):
            assert_provider_allowed(banned)


def test_brain_config_enforces_local_ollama_only():
    cfg = BrainConfig()
    assert cfg.provider == "ollama"
    assert cfg.ollama_base_url == "http://127.0.0.1:11434"

    with pytest.raises(ZeroCostPolicyError):
        BrainConfig(provider="claude")
    with pytest.raises(ZeroCostPolicyError):
        BrainConfig(provider="codex")
    with pytest.raises(ZeroCostViolationError):
        BrainConfig(ollama_base_url="https://api.openai.com/v1")


def test_local_endpoint_validator_blocks_external_hosts():
    assert validate_local_endpoint("http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    assert validate_local_endpoint("http://localhost:11434/") == "http://localhost:11434"

    for bad_url in (
        "https://api.openai.com/v1",
        "https://api.anthropic.com/v1",
        "https://generativelanguage.googleapis.com/v1",
        "https://api.groq.com/openai/v1",
        "https://example.com/ollama",
    ):
        with pytest.raises(ZeroCostViolationError):
            validate_local_endpoint(bad_url)


# ── 2. Hardware Awareness & Tier Recommendations ─────────────────────────

def test_hardware_recommendations_cover_standard_and_high_performance():
    # Ordinary 8 GB CPU-only laptop
    prof, model, _, _ = recommend_for_specs(8.0, 4, [])
    assert prof == "standard"
    assert model == "qwen3:1.7b"

    # Typical 16 GB CPU-only laptop
    prof, model, _, _ = recommend_for_specs(16.0, 8, [])
    assert prof == "standard"
    assert model == "qwen3:4b"

    # 32 GB RAM with integrated GPU (no dedicated NVIDIA GPU)
    igpu = [GPUInfo(name="Intel Arc 140T GPU", vendor="Intel", vram_gb=2.0, is_dedicated=False)]
    prof, model, alts, _ = recommend_for_specs(31.4, 16, igpu)
    assert prof == "high_performance"
    assert model == "qwen3:8b"
    assert "qwen3:4b" in alts

    # 32 GB RAM + dedicated 16 GB NVIDIA GPU
    dgpu = [GPUInfo(name="NVIDIA RTX 4080", vendor="NVIDIA", vram_gb=16.0, is_dedicated=True, backend="cuda")]
    prof, model, alts, _ = recommend_for_specs(32.0, 16, dgpu)
    assert prof == "high_performance"
    assert "qwen3:14b" in alts


def test_live_hardware_detection_runs_without_errors():
    hw = detect_hardware()
    assert hw.ram_total_gb > 0
    assert hw.cpu_logical_cores >= 1
    assert hw.recommended_profile in ("standard", "high_performance")
    assert "standard" in hw.profiles and "high_performance" in hw.profiles


# ── 3. JSON Parsing & Isolated Offline HTML Parsing ──────────────────────

def test_extract_json_handles_qwen3_think_tags():
    raw = "<think>Let me analyze the prospect...</think>\n```json\n{\"score\": 88, \"ok\": true}\n```"
    parsed = extract_json_payload(raw)
    assert parsed == {"score": 88, "ok": True}


def test_beautifulsoup_parser_works_offline():
    html = """
    <html>
      <head>
        <title>Acme Cloud</title>
        <meta name="description" content="Enterprise Kubernetes and SOC 2 workflows" />
      </head>
      <body>
        <h1>Ship faster on AWS</h1>
        <p>We are hiring DevOps engineers and preparing for SOC 2 Type II.</p>
        <a href="/careers">Careers</a>
        <script>console.log('react');</script>
      </body>
    </html>
    """
    parsed = parse_html_with_bs4(html, url="https://acme.example")
    assert parsed["title"] == "Acme Cloud"
    assert "Enterprise Kubernetes" in parsed["meta_description"]
    assert any("SOC 2" in f for f in parsed["extracted_facts"])


# ── 4. Multi-Product Isolation & Ollama Outage Failure Handling ──────────

@pytest.mark.asyncio
async def test_multi_product_scoring_and_outage_queueing(tmp_path):
    db_file = str(tmp_path / "test_harvey.db")
    repo = LocalSalesRepository(db_path=db_file)
    await load_seed_dataset(repo)

    # Save distinct product-specific ICPs for FlowPilot CI vs ShieldGrid Compliance
    await repo.save_product_icp(
        "prod_flowpilot",
        icp_summary="High-growth SaaS and FinTech engineering teams with slow Jenkins/GitHub Actions CI/CD pipelines.",
        target_industries=["FinTech / Payments", "B2B SaaS", "E-Commerce SaaS"],
        company_sizes=["50-250 employees", "Series A", "Series B"],
        decision_maker_titles=["VP of Engineering", "CTO", "Head of Platform"],
        pain_points=["40-minute Jenkins CI queues", "high GitHub Actions bills", "flaky staging"],
        buying_triggers=["hiring DevOps engineers", "CI/CD bottlenecks", "manual rollbacks"],
        disqualifiers=["local retail bakery", "no software engineering team"],
        model_used="test",
    )
    await repo.save_product_icp(
        "prod_shieldgrid",
        icp_summary="HealthTech and FinTech companies pursuing SOC 2 Type II, HIPAA, and ISO 27001 audits.",
        target_industries=["HealthTech / Digital Health", "FinTech / Enterprise Treasury"],
        company_sizes=["50-250 employees", "Series A", "Series B"],
        decision_maker_titles=["CISO", "VP of Security", "Head of Security"],
        pain_points=["manual compliance spreadsheets", "enterprise security review delays"],
        buying_triggers=["SOC 2 Type II audit", "HIPAA attestation", "hiring Compliance Manager"],
        disqualifiers=["local retail bakery", "no cloud workloads"],
        model_used="test",
    )

    flowpilot = await repo.get_product("prod_flowpilot")
    shieldgrid = await repo.get_product("prod_shieldgrid")
    meridian = await repo.get_prospect("prosp_meridian")
    carepulse = await repo.get_prospect("prosp_carepulse")
    bakery = await repo.get_prospect("prosp_oakridge")

    # Meridian (VP Eng + Jenkins bottleneck) should score high for FlowPilot
    s_mer_fp = score_prospect_deterministic(
        flowpilot, meridian, meridian["documents"],
        classify_signals_deterministic(flowpilot, meridian, meridian["documents"]),
    )
    # CarePulse (CISO + HIPAA/SOC2) should score high for ShieldGrid
    s_cp_sg = score_prospect_deterministic(
        shieldgrid, carepulse, carepulse["documents"],
        classify_signals_deterministic(shieldgrid, carepulse, carepulse["documents"]),
    )
    # Out-of-ICP local bakery should score much lower than Meridian & CarePulse
    s_bak_fp = score_prospect_deterministic(flowpilot, bakery, bakery["documents"], [])
    assert s_mer_fp["score_total"] > s_bak_fp["score_total"] + 25
    assert s_cp_sg["score_total"] > s_bak_fp["score_total"] + 25

    # Simulate Ollama UNAVAILABLE by pointing at an unused local loopback port
    dead_ollama = LocalOllamaClient(
        base_url="http://127.0.0.1:19999",
        model="qwen3:4b",
        audit_log_path=tmp_path / "audit.jsonl",
        db_logger=repo.log_inference,
    )
    engine = LocalSalesWorkflowEngine(repo=repo, ollama=dead_ollama)

    # 1. Business profile workflow queues cleanly when Ollama is down
    biz_res = await engine.run_business_profile_generation()
    assert biz_res["status"] == "queued_ollama_unavailable"
    assert biz_res["queued_task_id"]

    # 2. Prospect pipeline applies deterministic fallback AND queues full LLM run
    wf_res = await engine.run_prospect_workflow("prod_flowpilot", "prosp_meridian", step="full")
    assert wf_res["status"] == "queued_ollama_unavailable"
    assert wf_res["generation_mode"] == "deterministic_fallback"
    assert wf_res["score_result"]["score_total"] > 0

    # 3. Reply classification applies deterministic fallback AND queues LLM run
    rep_res = await engine.run_reply_classification("conv_meridian_interested")
    assert rep_res["status"] == "queued_ollama_unavailable"
    assert rep_res["classification"]["classified_intent"] == "interested"

    queued = await repo.list_tasks(status="queued")
    assert len(queued) == 3

    # Queue processor reports Ollama still down without losing tasks
    qproc = TaskQueueProcessor(repo=repo, ollama=dead_ollama, engine=engine)
    drain = await qproc.process_pending()
    assert drain["ollama_ready"] is False
    assert drain["remaining_queued"] == 3


def test_deterministic_reply_classifier_covers_all_intents():
    assert classify_reply_deterministic([{"sender": "prospect", "content": "Sounds great, let's book Thursday!"}])["classified_intent"] == "interested"
    assert classify_reply_deterministic([{"sender": "prospect", "content": "Can you share your pricing plans?"}])["classified_intent"] == "pricing_question"
    assert classify_reply_deterministic([{"sender": "prospect", "content": "Auto-reply: Out of office until Monday."}])["classified_intent"] == "out_of_office"
    assert classify_reply_deterministic([{"sender": "prospect", "content": "Not interested, please unsubscribe me."}])["classified_intent"] == "not_interested"
    assert classify_reply_deterministic([{"sender": "prospect", "content": "Wrong person — please reach out to Jane who handles this."}])["classified_intent"] == "wrong_person"


# ── 5. FastAPI Endpoints & Zero-Cost API Rejection ───────────────────────

@pytest.mark.asyncio
async def test_fastapi_routes_and_zero_cost_config_rejection(tmp_path):
    app = create_app(db_path=str(tmp_path / "api_test.db"))
    await app.state.runtime.startup()
    await load_seed_dataset(app.state.runtime.repo)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        st = await client.get("/api/system/status")
        assert st.status_code == 200
        assert st.json()["zero_cost_policy"]["cloud_llm_blocked"] is True
        assert st.json()["zero_cost_policy"]["total_llm_cost_usd"] == 0.0

        # Attempting to point Ollama at OpenAI must be rejected with HTTP 403
        bad = await client.post(
            "/api/system/config",
            json={"ollama_base_url": "https://api.openai.com/v1"},
        )
        assert bad.status_code == 403

        prods = await client.get("/api/products")
        assert prods.status_code == 200
        assert len(prods.json()["products"]) == 2

        det = await client.post("/api/workflows/deterministic-score/prod_flowpilot")
        assert det.status_code == 200
        assert len(det.json()["results"]) == 6
