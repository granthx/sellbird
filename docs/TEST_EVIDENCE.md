# Test Evidence & Captured Local Inference Logs

All test evidence below was generated locally on a machine **without a dedicated NVIDIA GPU** (`Intel Core Ultra 9 285H`, `31.37 GB RAM`, CPU inference via `Ollama v0.40.19` + `qwen3:4b` Apache-2.0 + local `sentence-transformers/all-MiniLM-L6-v2` Apache-2.0).

Full raw JSON evidence is preserved in [offline_acceptance_evidence.json](offline_acceptance_evidence.json).

---

## 1. Automated Unit, Policy, Failure-Handling & API Test Suite

Command:
```bash
pytest tests/test_local_ai_agent.py -v
```

Result: **10 / 10 PASSED**
- `test_cloud_providers_are_blocked` — PASS
- `test_brain_config_enforces_local_ollama_only` — PASS
- `test_local_endpoint_validator_blocks_external_hosts` — PASS
- `test_hardware_recommendations_cover_standard_and_high_performance` — PASS
- `test_live_hardware_detection_runs_without_errors` — PASS
- `test_extract_json_handles_qwen3_think_tags` — PASS
- `test_beautifulsoup_parser_works_offline` — PASS
- `test_multi_product_scoring_and_outage_queueing` — PASS
- `test_deterministic_reply_classifier_covers_all_intents` — PASS
- `test_fastapi_routes_and_zero_cost_config_rejection` — PASS

---

## 2. Static & Runtime Zero-LLM-Cost Audit

Command:
```bash
python scripts/verify_zero_cost.py
```

Output:
```text
ZERO-COST COMPLIANCE CHECK PASSED:
  [PASS] Zero paid LLM SDKs in requirements.txt and pyproject.toml
  [PASS] BrainConfig enforces local 'ollama' only (claude/codex/openai/anthropic/gemini blocked)
  [PASS] LocalInferenceGuard rejects all non-loopback / cloud LLM endpoints
  [PASS] Frontend bundle has zero external CDN links (100% offline-renderable)
```

---

## 3. Final Offline Acceptance Test (All 8 Mandatory Workflows)

Executed with `HARVEY_STRICT_OFFLINE=1`, `HF_HUB_OFFLINE=1`, and an in-process **non-loopback TCP socket blocker** (`scripts/offline_acceptance_test.py --model qwen3:4b`) guaranteeing zero external network connections:

| Metric | Verified Value |
|---|---|
| **Local Model** | `qwen3:4b` (Apache-2.0) |
| **Local Inference Endpoint** | `http://127.0.0.1:11434/api/chat` |
| **Local Embeddings Backend** | `sentence_transformers_local` (`all-MiniLM-L6-v2`, Apache-2.0) |
| **Total Local LLM Calls** | **12** (12 OK, 0 failed) |
| **External LLM Calls** | **0** |
| **Total Prompt + Completion Tokens** | `7,466` prompt + `3,431` completion |
| **Total LLM Cost (USD)** | **`$0.00`** |
| **Hardware Compute Mode** | CPU-only (`31.37 GB RAM`, `has_dedicated_gpu: false`) |

### Sample Captured Outputs Across All 8 Workflows

1. **Business Profile Generation:** Generated structured summary, mission, value proposition, 5 capabilities, target market, 2 quantified proof points, and brand voice for *NovaStack Systems* from local SQLite company documents.
2. **Product-Specific ICP Generation:** Generated distinct ICPs and local Sentence-Transformer embeddings for both *FlowPilot CI* (CI/CD & DevOps bottlenecks) and *ShieldGrid Compliance* (`Head of Security`, `CISO`, `Head of Compliance`, SOC 2/HIPAA/ISO 27001).
3. **Prospect Research (Local Data):** Extracted 6 tech-stack items (`Go`, `TypeScript`, `Kubernetes`, `AWS EKS`, `Terraform`, `GitHub`), 5 initiatives, and 6 factual evidence items for *Meridian Pay* strictly from stored snapshots.
4. **Buying-Signal Classification:** Classified **5 high/medium-confidence buying signals** for *Meridian Pay × FlowPilot CI*, topped by *"42-minute monorepo CI pipeline causing release delays"* (confidence `0.92`) and *"Manual rollbacks during payment API rollouts"* (confidence `0.95`).
5. **Problem Statement Generation:**
   - **Headline:** *"Manual rollbacks and 42-minute CI pipelines are delaying payment API rollouts at Meridian Pay"*
6. **Personalised Sales Email Generation:**
   - **Subject:** `Payment API rollouts: 42-min pipeline delays?`
   - **Body:** *"Priya, Meridian Pay's recent payment API rollouts required manual rollbacks — a sign your 42-minute monorepo CI pipeline is causing release delays. With 58 engineers now scaling payments, this bottleneck risks Friday outages and compliance gaps. FlowPilot CI cuts release cycles by up to 70% via self-healing build caching and automated canary rollbacks. Get a free 48-hour pipeline bottleneck audit with a concrete build-time reduction plan — no DevOps hires needed."*
   - **Grounded Local Citations:** 3 verbatim facts from stored research.
7. **Hybrid Prospect Scoring & Prioritisation:**
   - **Meridian Pay × FlowPilot CI:** **`90 / 100 (hot)`** — Rule ICP `24/30`, Local Sentence-Transformers Semantic Similarity `0.65 (+27/30)`, Buying Signals `25/25`, Local Qwen3 Qualification `14/15`.
   - **Oakridge Local Bakery × FlowPilot CI (out-of-ICP control):** **`21 / 100 (cold)`** — Local Semantic Similarity `0.21 (+4/30)`, Buying Signals `0/25`, Local Qwen3 Qualification `0/15`.
8. **Reply Classification (Sample Conversations):**
   - *Meridian Pay* → **`interested`** (`0.90`, `engaged`, suggested Thursday 2pm CT scheduling reply)
   - *CarePulse Diagnostics* → **`objection`** (`0.90`, `qualifying`, addressed read-only IAM & PHI boundaries)
   - *Oakridge Local Bakery* → **`not_interested`** (`0.90`, `closed_lost`, respectful unsubscribe confirmation)

---

## 4. Sample Local Inference Audit Log Excerpt

```json
{"id": "48e2c9e154f5", "workflow_type": "business_profile_generation", "node_name": "generate_profile_llm", "model": "qwen3:4b", "endpoint": "http://127.0.0.1:11434/api/chat", "prompt_tokens": 423, "completion_tokens": 382, "latency_ms": 46817, "cost_usd": 0.0, "is_local": true, "status": "ok"}
{"id": "bafa6da5d48e", "workflow_type": "reply_classification", "node_name": "classify_reply_llm", "model": "qwen3:4b", "endpoint": "http://127.0.0.1:11434/api/chat", "prompt_tokens": 272, "completion_tokens": 152, "latency_ms": 21369, "cost_usd": 0.0, "is_local": true, "status": "ok"}
```
