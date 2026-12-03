# Harvey Local — Multi-Product AI Sales Agent (100% Local, Zero LLM Cost)

> Forked and extended from [ethanplusai/harvey](https://github.com/ethanplusai/harvey) (now Sellbird) for **EDXSO AI Engineer Intern Assignment 2**.

A fully local, multi-product B2B AI sales agent that runs **entirely on your own computer** with **$0.00 LLM API cost** and **zero cloud AI dependencies**. After initial setup and model download, all 8 core AI sales workflows operate **100% offline** with internet disconnected.

---

## Key Capabilities

- **Zero-LLM-Cost Architecture:** Runs strictly on local **Ollama** (`http://127.0.0.1:11434`) with open-source **Qwen3** models (Apache-2.0) and local **Sentence-Transformers** (`all-MiniLM-L6-v2`, Apache-2.0). All cloud providers (`Claude`, `Codex`, `OpenAI`, `Anthropic`, `Gemini`) and paid enrichment APIs are permanently blocked by `sellbird/local_ai/policy.py`.
- **Multi-Product Sales Engine:** Manage multiple products under one company (e.g., *FlowPilot CI* and *ShieldGrid Compliance*), each with its own product-specific ICP, buying-signal classification, problem statements, hybrid prospect scores, personalised emails, and reply triage.
- **LangGraph Orchestration:** Stateful, traceable `StateGraph` workflows in `sellbird/local_ai/workflows.py` covering all 8 mandatory offline workflows with structured JSON validation and audit logging.
- **Hardware Awareness:** Automatically detects RAM, CPU cores, and GPU (no dedicated GPU required) and recommends **Standard Laptop** (`qwen3:1.7b` / `qwen3:4b`) vs **High-Performance** (`qwen3:8b` / `qwen3:14b`) configurations.
- **Failure Handling & Deferred Queueing:** If Ollama is unavailable, the system **never** falls back to cloud APIs. It surfaces a clear error banner, preserves deterministic non-LLM functionality (CRUD + rule & local-embedding scoring + deterministic reply triage), and queues LLM tasks in SQLite (`ai_task_queue`) for recovery once Ollama resumes.
- **Isolated Public-Web Research:** Optional permitted public-web collection using **BeautifulSoup4**, **Playwright**, and **Scrapy** (`ROBOTSTXT_OBEY=True`) is strictly isolated from local AI inference and saves snapshots to SQLite for offline AI analysis.
- **Offline-Safe React Dashboard:** Compiled locally with zero external CDN dependencies and served directly by FastAPI on `http://127.0.0.1:8000`.

---

## All 8 Mandatory Offline Local-AI Workflows

1. **Business Profile Generation** from locally stored company documents (`POST /api/business/generate`)
2. **Product-Specific ICP Generation** with local embedding generation (`POST /api/products/{id}/generate-icp`)
3. **Prospect Research** strictly from locally stored documents (`POST /api/workflows/prospect/research`)
4. **Buying-Signal Classification** scoped to the active product (`POST /api/workflows/prospect/signals`)
5. **Problem Statement Generation** grounded in verified local facts (`POST /api/workflows/prospect/problem_statement`)
6. **Personalised Sales Email Generation** with evidence citations (`POST /api/workflows/prospect/email`)
7. **Hybrid Prospect Scoring & Prioritisation** (Rule ICP /30 + Local Embeddings /30 + Signals /25 + Local LLM Fit /15) (`POST /api/workflows/prospect/score`)
8. **Reply Classification** on sample conversations (`POST /api/conversations/{id}/classify`)

---

## Reproducible Local Setup

### Prerequisites
- Python **3.11+**
- Node.js **20+** (only if rebuilding the React frontend)
- [Ollama](https://ollama.com/) installed locally

### 1. Install Ollama & Pull Open-Weight Models (One-Time Online Setup)
```bash
# Start Ollama locally (if not already running)
ollama serve

# Pull Standard Laptop models (Apache-2.0)
ollama pull qwen3:4b
ollama pull qwen3:1.7b

# Optional High-Performance model (for >=24 GB RAM or >=8 GB GPU)
ollama pull qwen3:8b
```

### 2. Install Python Dependencies & Pre-Cache Local Embeddings
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Pre-cache Sentence-Transformers model locally for 100% offline execution
python -c "from sellbird.local_ai.embeddings import get_embedding_engine; get_embedding_engine().ensure_local_cache()"
```

### 3. Build React Frontend (Optional — pre-built bundle or rebuild cleanly)
```bash
cd frontend
npm install
npm run build
cd ..
```

### 4. Launch the Application
```bash
python run_local_agent.py
```
Open **`http://127.0.0.1:8000`** in your browser. A realistic multi-product local demo dataset (2 products, 6 prospects, 6 sample conversations) is loaded automatically on first startup.

---

## Verification & Offline Acceptance Test

### Run Automated Unit & Compliance Tests
```bash
pytest tests/test_local_ai_agent.py -v
python scripts/verify_zero_cost.py
```

### Run Final Offline Acceptance Test (Disconnect Internet First!)
Turn off Wi-Fi / enable Airplane Mode, ensure local `ollama serve` is running, and execute:
```bash
python scripts/offline_acceptance_test.py --model qwen3:4b
```
This script enforces an in-process **non-loopback TCP socket blocker**, runs all 8 workflows end-to-end against local Ollama + local Sentence-Transformers + SQLite, and writes verifiable evidence logs to `docs/offline_acceptance_evidence.json`.

---

## Documentation Index

- [Technical Architecture & Hardware Logic](docs/TECHNICAL_ARCHITECTURE.md)
- [Cost Verification & Complete Model/Library Licenses](docs/COST_AND_LICENSING.md)
- [Test Evidence & Captured Local Inference Logs](docs/TEST_EVIDENCE.md)
- [Known Limitations & Simulated Functionality Disclosure](docs/KNOWN_LIMITATIONS.md)
- [5–10 Minute Demo Recording Walkthrough](docs/DEMO_SCRIPT.md)
