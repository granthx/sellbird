# Cost, Dependency & License Verification Statement

## 1. Zero-LLM-Cost Compliance Statement

This application operates with **$0.00 LLM API cost** and **zero cloud-hosted AI inference**:

- **No OpenAI API** (SDK not installed; `api.openai.com` hard-blocked).
- **No Anthropic API** (SDK not installed; `api.anthropic.com` hard-blocked).
- **No Claude Code subscription** (`claude` provider permanently blocked in `BrainConfig` and `Brain`).
- **No Codex / ChatGPT subscription** (`codex` provider permanently blocked in `BrainConfig` and `Brain`).
- **No Gemini API** (SDK not installed; `googleapis.com` hard-blocked).
- **No paid AI agent platforms** (LangSmith / cloud telemetry explicitly disabled via `LANGCHAIN_TRACING_V2=false`).
- **No paid prospecting, SERP, or enrichment APIs** (`PAID_SERVICES_DISABLED = True`; public web research uses only local Scrapy, BeautifulSoup4, and Playwright).
- **No silent cloud fallback** when local Ollama is stopped — requests cleanly degrade to deterministic local logic and queue in SQLite (`ai_task_queue`).

### Automated Verification
Run both verification scripts from the repository root:

```bash
# Static & runtime zero-cost guardrail check
python scripts/verify_zero_cost.py

# End-to-end 8-workflow offline acceptance test with non-loopback TCP socket blocker
python scripts/offline_acceptance_test.py --model qwen3:4b
```

Every local model inference call is logged to SQLite (`inference_logs` table) and `data/inference_audit.jsonl` showing `endpoint: "http://127.0.0.1:11434/api/chat"`, `is_local: true`, and `cost_usd: 0.0`.

---

## 2. Complete Model & Software License Inventory

Per Section 4 of the assignment, we do **not** assume open-weight means open-source. Every model and major dependency's exact verified license is documented below:

### Local AI Models
| Model | Role | License | OSI Permissive? | Source |
|---|---|---|---|---|
| **Qwen3 1.7B (`qwen3:1.7b`)** | Standard Light local LLM (8–12 GB laptops) | **Apache-2.0** | Yes | `https://huggingface.co/Qwen/Qwen3-1.7B` |
| **Qwen3 4B (`qwen3:4b`)** | Standard Laptop default local LLM | **Apache-2.0** | Yes | `https://huggingface.co/Qwen/Qwen3-4B` |
| **Qwen3 8B (`qwen3:8b`)** | High-Performance default local LLM | **Apache-2.0** | Yes | `https://huggingface.co/Qwen/Qwen3-8B` |
| **Qwen3 14B (`qwen3:14b`)** | High-Performance max-quality optional LLM | **Apache-2.0** | Yes | `https://huggingface.co/Qwen/Qwen3-14B` |
| **all-MiniLM-L6-v2** | Local Sentence-Transformers embeddings | **Apache-2.0** | Yes | `https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2` |

### Core Runtime & Backend Libraries
| Component / Library | Role | Exact License |
|---|---|---|
| **Upstream Base: Harvey / Sellbird** (`ethanplusai/harvey`) | Forked base repository (`v0.5.0`) | **AGPL-3.0-only** (`v0.4.0+`; earlier `v0.3.x` Harvey code under **MIT** per `NOTICE`) |
| **Ollama** | Local LLM inference server | **MIT** |
| **Python 3.11+ / 3.13** | Orchestration runtime | **PSF-2.0** |
| **SQLite** | Local embedded database | **Public Domain** |
| **aiosqlite** | Async SQLite driver | **MIT** |
| **FastAPI** | Backend REST API framework | **MIT** |
| **Uvicorn** | ASGI server | **BSD-3-Clause** |
| **Pydantic v2** | Schema validation | **MIT** |
| **LangGraph** | Stateful multi-step workflow orchestration | **MIT** |
| **langchain-core** | Core prompt/message abstractions | **MIT** |
| **langchain-ollama** | Local Ollama integration (`ChatOllama`) | **MIT** |
| **sentence-transformers** | Local semantic embedding framework | **Apache-2.0** |
| **PyTorch** | CPU tensor backend for embeddings | **BSD-3-Clause** |
| **scikit-learn / NumPy / SciPy** | Numerical utilities | **BSD-3-Clause** |
| **Scrapy** | Robots-compliant public web crawler | **BSD-3-Clause** |
| **BeautifulSoup4** | HTML parsing & offline extraction | **MIT** |
| **Playwright** | JS-rendered public web fetcher | **Apache-2.0** |
| **HTTPX** | Local/public async HTTP client | **BSD-3-Clause** |
| **psutil** | Cross-platform RAM/CPU hardware detection | **BSD-3-Clause** |
| **pytest / pytest-asyncio** | Automated test suite | **MIT / Apache-2.0** |

### Frontend Dashboard Dependencies (Bundled Offline)
| Component | Role | Exact License |
|---|---|---|
| **React 18 / React-DOM** | UI component framework | **MIT** |
| **Vite** | Frontend bundler | **MIT** |
| **TypeScript** | Static typing | **Apache-2.0** |
| **Tailwind CSS** | Local compiled styling | **MIT** |
| **lucide-react** | Bundled local SVG icons | **ISC** |

> **Transparency Note on Upstream Base License:** The assignment required forking `https://github.com/ethanplusai/harvey`. Upstream transitioned from MIT (`v0.3.x`) to **AGPL-3.0-only** in `v0.4.0` (while retaining MIT notices for prior code). All newly authored local AI modules (`sellbird/local_ai/`, `frontend/`, `scripts/`) and all added models/libraries strictly use permissive **Apache-2.0 / MIT / BSD / ISC** licenses.
