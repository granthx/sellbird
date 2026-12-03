# Technical Architecture — Local Multi-Product Harvey AI Sales Agent

## 1. System Overview

This project forks and extends the open-source **Harvey AI Sales Agent** (`https://github.com/ethanplusai/harvey`, renamed upstream to Sellbird v0.5.0) into a **100% locally running, zero-LLM-cost, multi-product AI sales agent**.

All cloud LLM dependencies from upstream Harvey (`claude` headless CLI and `codex` CLI) and all paid enrichment/outreach integrations are permanently disabled behind hard runtime policy guards. All 8 required sales-agent AI workflows run completely offline on local hardware using **Ollama (Qwen3)**, **Sentence-Transformers (`all-MiniLM-L6-v2`)**, **LangGraph**, **FastAPI**, **SQLite**, and a bundled offline-safe **React** dashboard.

---

## 2. Architecture & Strict Online/Offline Isolation

```text
+-------------------------------------------------------------------+
| React 18 + TypeScript + Tailwind Dashboard (Static Local Bundle)  |
| - Zero external CDN links / fonts                                 |
| - Multi-product workspace switcher + live Ollama health banner    |
+---------------------------------+---------------------------------+
                                  | HTTP (127.0.0.1:8000)
                                  v
+-------------------------------------------------------------------+
| FastAPI Backend (sellbird/local_ai/api.py)                        |
+--------+---------------------+-------------------------+----------+
         |                     |                         |
         v                     v                         v
+-------------------+  +--------------------+   +--------------------+
| LangGraph Engine  |  | Hardware Detector  |   | Isolated Public    |
| (workflows.py)    |  | (hardware.py)      |   | Web Collector      |
| - Business Profile|  | - RAM / CPU / GPU  |   | (web_collector.py) |
| - Product ICP     |  | - Standard vs      |   | - BeautifulSoup4   |
| - Prospect Pipe   |  |   High-Performance |   | - Playwright       |
| - Reply Triage    |  +--------------------+   | - Scrapy (robots)  |
+----+---------+----+                           | [Online-only; NO   |
     |         |                                |  LLM calls ever]   |
     v         v                                +---------+----------+
+---------+ +-------------------------+                   |
| Local   | | Local Sentence-         |                   | Saves raw
| Ollama  | | Transformers            |                   | snapshots
| Guard   | | (all-MiniLM-L6-v2)      |                   v
| 127.0.0 | | Cached locally in       |         +--------------------+
| .1:11434| | data/models/embeddings/ |         | SQLite Local DB    |
| Qwen3   | +-------------------------+         | data/sellbird.db   |
+----+----+                                     | + Audit JSONL Log  |
     | If Ollama unavailable:                   +--------------------+
     | NEVER call cloud APIs -> Deterministic
     | fallback + SQLite ai_task_queue
     v
```

### Separation of Local AI vs. External Web Research
- **Local AI Core (`sellbird/local_ai/workflows.py`, `ollama_client.py`, `embeddings.py`)** reads **exclusively** from local SQLite tables and talks **exclusively** to `http://127.0.0.1:11434`. It works identically with Wi-Fi disabled.
- **Public Web Collector (`sellbird/local_ai/web_collector.py`)** is completely decoupled: it only executes on explicit user request for permitted public URLs using **BeautifulSoup4**, **Playwright**, or **Scrapy** (`ROBOTSTXT_OBEY=True`), never invokes any LLM, and stores extracted text snapshots in SQLite (`prospect_documents`). Once collected, all downstream AI runs 100% offline.

---

## 3. LangGraph Multi-Product Orchestration

We use **LangGraph (`StateGraph`)** + **`langchain-ollama` (`ChatOllama`)** (MIT licensed; `LANGCHAIN_TRACING_V2=false` enforced at import time) to orchestrate four stateful workflows:

1. **Business Profile Graph (`run_business_profile_generation`)** — Reads local company documents from SQLite → invokes local Qwen3 in structured JSON mode → persists executive summary, mission, value proposition, capabilities, proof points, and brand voice.
2. **Product-Specific ICP Graph (`run_product_icp_generation`)** — Combines Business Profile + selected Product specs → generates product-isolated ICP (industries, company sizes, decision-maker titles, pain points, buying triggers, disqualifiers) → computes local Sentence-Transformer ICP embedding → saves to `product_icps`.
3. **Prospect Intelligence & Outreach Graph (`run_prospect_workflow`)** — Runs per `(product_id, prospect_id)` strictly on local `prospect_documents`, supporting step-by-step or full end-to-end execution:
   - `load_local_data` → `health_router`
   - `research` (Workflow #3) → `signals` (Workflow #4) → `problem_statement` (Workflow #5) → `score` (Workflow #7: hybrid Rule /30 + Local Embeddings /30 + Signals /25 + Local Qwen3 Qualification /15) → `email` (Workflow #6: evidence-grounded cold email citing local facts).
   - If Ollama is down, `health_router` routes cleanly to `offline_fallback` (deterministic rules + local embeddings + enqueues task in `ai_task_queue`).
4. **Reply Classification Graph (`run_reply_classification`)** — Classifies sample conversation threads into intent (`interested`, `objection`, `pricing_question`, `timing_later`, `not_interested`, `out_of_office`, `wrong_person`), confidence, sentiment, recommended pipeline stage, key points, and suggested next response — with deterministic fallback + queueing if Ollama is down.

---

## 4. Hardware Awareness & Model Selection Logic (`sellbird/local_ai/hardware.py`)

The system inspects RAM (`psutil`), CPU cores/model, and GPU hardware (NVIDIA `nvidia-smi`, Windows CIM `Win32_VideoController` including Intel Arc / AMD iGPUs, macOS Apple Silicon) **without assuming a dedicated GPU**:

| Detected Tier | Criteria | Recommended Model | Context (`num_ctx`) | Profile |
|---|---|---|---|---|
| **Standard Light** | `< 12 GB RAM`, CPU-only | `qwen3:1.7b` (~1.4 GB) | `4096` | `standard` |
| **Standard Laptop** | `12–23 GB RAM`, CPU/iGPU | `qwen3:4b` (~2.6 GB) | `4096` | `standard` |
| **High-Performance** | `≥ 24 GB RAM` or `≥ 8 GB VRAM` | `qwen3:8b` (~5.2 GB) | `8192` | `high_performance` |
| **Max Quality Option** | `≥ 32 GB RAM` or `≥ 12 GB VRAM` | `qwen3:14b` (~9.3 GB) | `8192` | `high_performance` |

Users can switch between the **Standard** and **High-Performance** presets or pick any locally installed Ollama model from the **7. System & Audit Logs** tab at any time.

---

## 5. Failure Handling When Ollama Is Unavailable (`sellbird/local_ai/task_queue.py`)

If Ollama is stopped, unreachable, or missing the active model:
1. **Zero Cloud Fallback:** `LocalInferenceGuard` makes external LLM routing impossible.
2. **Clear Actionable Error:** The UI displays a persistent red banner showing the exact local endpoint error and recovery command (`ollama serve` or `ollama pull <model>`).
3. **Deterministic Non-LLM Continuity:** CRUD operations, browsing stored intelligence, deterministic rule + Sentence-Transformers prospect scoring (`/api/workflows/deterministic-score/{product_id}`), deterministic buying-signal matching, and deterministic reply triage continue working without Ollama.
4. **Persistent SQLite Task Queue (`ai_task_queue`):** Any LLM workflow requested during an outage is saved with `status = 'queued'` (API returns `HTTP 202`). Once Ollama restarts, clicking **Process Queue Now** (or `POST /api/system/queue/process`) drains all queued jobs sequentially and logs every local inference call.

---

## 6. Traceable Local Execution & Zero-Cost Guardrails

- `sellbird/local_ai/policy.py` enforces `ALLOWED_PROVIDERS = {"ollama"}` and validates every inference URL against loopback (`127.0.0.1`, `localhost`, `::1`, or explicit private RFC1918 LAN IP via `HARVEY_ALLOW_LAN_OLLAMA=1`).
- `sellbird/brain.py` and `sellbird/config.py` default to `ollama` and reject `claude` / `codex` with `ZeroCostPolicyError`.
- Every local LLM request is recorded in both SQLite (`inference_logs`) and `data/inference_audit.jsonl` with timestamp, workflow/node, model, local endpoint, token counts, latency (ms), `is_local: true`, and `cost_usd: 0.0`.
