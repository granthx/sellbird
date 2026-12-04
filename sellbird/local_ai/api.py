"""FastAPI backend for Local Multi-Product Harvey AI Sales Agent.

Serves:
- All REST API endpoints under `/api/*` for business profiles, multi-product
  catalog, product-specific ICPs, local prospect store, isolated public-web
  collection, all 8 offline LangGraph local-AI workflows, hardware awareness,
  Ollama failure handling & SQLite task queue, and verifiable inference logs.
- Static offline-safe React dashboard build from `frontend/dist` at `/`.
"""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from sellbird.local_ai.deterministic import score_prospect_deterministic
from sellbird.local_ai.embeddings import get_embedding_engine
from sellbird.local_ai.hardware import CONFIGURATION_PROFILES, detect_hardware
from sellbird.local_ai.ollama_client import LocalOllamaClient
from sellbird.local_ai.policy import (
    PAID_SERVICES_DISABLED,
    ZeroCostPolicyError,
    ZeroCostViolationError,
    enforce_zero_telemetry_env,
)
from sellbird.local_ai.repository import LocalSalesRepository
from sellbird.local_ai.seed_data import load_seed_dataset
from sellbird.local_ai.task_queue import TaskQueueProcessor
from sellbird.local_ai.web_collector import collect_public_url
from sellbird.local_ai.workflows import LocalSalesWorkflowEngine
from sellbird.paths import PROJECT_ROOT

logger = logging.getLogger("sellbird.local_ai.api")

FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"


# ── Pydantic Request Schemas ─────────────────────────────────────────────

class SystemConfigUpdate(BaseModel):
    profile: str | None = None  # "standard" | "high_performance"
    model: str | None = None
    num_ctx: int | None = None
    temperature: float | None = None
    ollama_base_url: str | None = None


class BusinessDocIn(BaseModel):
    title: str
    content: str


class BusinessProfileIn(BaseModel):
    id: str | None = None
    company_name: str
    website: str = ""
    raw_documents: list[BusinessDocIn] = Field(default_factory=list)


class ProductIn(BaseModel):
    id: str | None = None
    business_profile_id: str = ""
    name: str
    tagline: str = ""
    description: str = ""
    pricing: str = ""
    key_benefits: list[str] = Field(default_factory=list)
    differentiators: list[str] = Field(default_factory=list)
    offer_entry: str = ""


class ProspectIn(BaseModel):
    id: str | None = None
    company_name: str
    domain: str = ""
    website: str = ""
    industry: str = ""
    company_size: str = ""
    location: str = ""
    contact_name: str = ""
    contact_title: str = ""
    contact_email: str = ""
    source: str = "local_import"
    notes: str = ""


class ProspectDocIn(BaseModel):
    title: str
    raw_text: str
    source_url: str = ""
    collector_type: str = "local_stored"
    extracted_facts: list[str] = Field(default_factory=list)


class WebCollectIn(BaseModel):
    url: str
    method: str = "beautifulsoup4"  # beautifulsoup4 | playwright | scrapy


class ProspectWorkflowIn(BaseModel):
    product_id: str
    prospect_id: str


class DraftStatusIn(BaseModel):
    status: str  # draft | approved | simulated_sent


class ConversationMsgIn(BaseModel):
    sender: str  # "harvey" | "prospect"
    content: str


class ConversationIn(BaseModel):
    id: str | None = None
    product_id: str
    prospect_id: str = ""
    prospect_name: str = ""
    prospect_company: str = ""
    subject: str = ""
    messages: list[ConversationMsgIn]


# ── App Container ────────────────────────────────────────────────────────

class LocalAgentRuntime:
    def __init__(self, db_path: str | None = None):
        enforce_zero_telemetry_env()
        self.repo = LocalSalesRepository(db_path=db_path)
        self.embeddings = get_embedding_engine()
        self.ollama = LocalOllamaClient(db_logger=self.repo.log_inference)
        self.workflows = LocalSalesWorkflowEngine(
            repo=self.repo, ollama=self.ollama, embeddings=self.embeddings
        )
        self.queue = TaskQueueProcessor(
            repo=self.repo, ollama=self.ollama, engine=self.workflows
        )
        self.hardware_cache: dict[str, Any] | None = None

    async def startup(self) -> None:
        await self.repo.init()
        # Pre-warm local Sentence-Transformers in a background thread so first scoring never stalls requests
        asyncio.create_task(asyncio.to_thread(self.embeddings._load_model))
        # Auto-select an installed local model if configured model isn't pulled yet
        hw = await asyncio.to_thread(detect_hardware)
        self.hardware_cache = hw.to_dict()
        health = await self.ollama.check_health()
        if health["available"] and not health["active_model_installed"]:
            installed = health.get("installed_models") or []
            preferred = [hw.recommended_model, *hw.alternative_models, "qwen3:4b", "qwen3:1.7b", "qwen3:8b"]
            picked = next((m for m in preferred if m in installed), installed[0] if installed else None)
            if picked:
                self.ollama.configure(model=picked, profile=hw.recommended_profile)
        elif not os.environ.get("OLLAMA_MODEL"):
            # Align initial profile metadata with detected hardware
            prof = CONFIGURATION_PROFILES.get(hw.recommended_profile, {})
            self.ollama.active_profile = hw.recommended_profile
            if health["available"] and hw.recommended_model in (health.get("installed_models") or []):
                self.ollama.configure(
                    model=hw.recommended_model,
                    num_ctx=prof.get("num_ctx", 4096),
                    profile=hw.recommended_profile,
                )


def create_app(db_path: str | None = None) -> FastAPI:
    runtime = LocalAgentRuntime(db_path=db_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await runtime.startup()
        # Seed demo data automatically if DB is completely fresh
        products = await runtime.repo.list_products()
        if not products and os.environ.get("HARVEY_AUTO_SEED", "1") == "1":
            await load_seed_dataset(runtime.repo)
            logger.info("Loaded initial multi-product local demo dataset.")
        yield

    app = FastAPI(
        title="Harvey Local Multi-Product AI Sales Agent",
        description=(
            "100% Local, Zero-LLM-Cost Multi-Product AI Sales Agent powered by "
            "Ollama (Qwen3), LangGraph, Sentence-Transformers, SQLite, and FastAPI."
        ),
        version="1.0.0-local",
        lifespan=lifespan,
    )
    app.state.runtime = runtime

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api = APIRouter(prefix="/api")

    # ── System, Hardware, Zero-Cost & Queue Routes ───────────────────────

    @api.get("/system/status")
    async def system_status():
        health = await runtime.ollama.check_health()
        inf_summary = await runtime.repo.get_inference_summary()
        queued = await runtime.repo.list_tasks(status="queued", limit=200)
        return {
            "ollama": health,
            "active_profile": runtime.ollama.active_profile,
            "active_model": runtime.ollama.model,
            "num_ctx": runtime.ollama.num_ctx,
            "temperature": runtime.ollama.temperature,
            "embeddings": runtime.embeddings.backend_info,
            "zero_cost_policy": {
                "cloud_llm_blocked": True,
                "paid_enrichment_disabled": PAID_SERVICES_DISABLED,
                "silent_cloud_fallback": False,
                "local_endpoint_only": True,
                "total_llm_cost_usd": 0.0,
            },
            "queue_pending_count": len(queued),
            "inference_summary": inf_summary,
        }

    @api.get("/system/hardware")
    async def system_hardware(refresh: bool = False):
        if refresh or runtime.hardware_cache is None:
            runtime.hardware_cache = await asyncio.to_thread(lambda: detect_hardware().to_dict())
        health = await runtime.ollama.check_health()
        return {
            "hardware": runtime.hardware_cache,
            "ollama": health,
            "active_profile": runtime.ollama.active_profile,
            "active_model": runtime.ollama.model,
            "num_ctx": runtime.ollama.num_ctx,
        }

    @api.post("/system/config")
    async def update_system_config(body: SystemConfigUpdate):
        try:
            if body.profile:
                prof = CONFIGURATION_PROFILES.get(body.profile)
                if not prof:
                    raise HTTPException(status_code=400, detail=f"Unknown profile '{body.profile}'")
                runtime.ollama.configure(
                    profile=body.profile,
                    model=body.model or prof["default_model"],
                    num_ctx=body.num_ctx or prof["num_ctx"],
                    temperature=body.temperature if body.temperature is not None else prof["temperature"],
                    base_url=body.ollama_base_url,
                )
            else:
                runtime.ollama.configure(
                    model=body.model,
                    num_ctx=body.num_ctx,
                    temperature=body.temperature,
                    base_url=body.ollama_base_url,
                )
        except (ZeroCostPolicyError, ZeroCostViolationError) as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return await system_status()

    @api.post("/system/seed")
    async def seed_demo():
        return await load_seed_dataset(runtime.repo)

    @api.get("/system/logs")
    async def get_logs(limit: int = Query(default=100, ge=1, le=500)):
        logs = await runtime.repo.list_inference_logs(limit=limit)
        summary = await runtime.repo.get_inference_summary()
        return {"summary": summary, "logs": logs}

    @api.get("/system/queue")
    async def list_queue(status: str | None = None):
        tasks = await runtime.repo.list_tasks(status=status, limit=100)
        return {"tasks": tasks}

    @api.post("/system/queue/process")
    async def process_queue():
        return await runtime.queue.process_pending(max_tasks=20)

    # ── Business Profile Routes (Workflow #1) ────────────────────────────

    @api.get("/business")
    async def get_business():
        biz = await runtime.repo.get_business_profile()
        return {"business": biz}

    @api.put("/business")
    async def save_business(body: BusinessProfileIn):
        biz = await runtime.repo.upsert_business_profile(
            profile_id=body.id,
            company_name=body.company_name,
            website=body.website,
            raw_documents=[d.model_dump() for d in body.raw_documents],
        )
        return {"business": biz}

    @api.post("/business/generate")
    async def generate_business_profile(profile_id: str | None = None):
        try:
            res = await runtime.workflows.run_business_profile_generation(profile_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if res.get("status") == "queued_ollama_unavailable":
            return JSONResponse(status_code=202, content=res)
        return res

    # ── Multi-Product & ICP Routes (Workflow #2) ─────────────────────────

    @api.get("/products")
    async def list_products():
        return {"products": await runtime.repo.list_products()}

    @api.post("/products")
    async def create_or_update_product(body: ProductIn):
        prod = await runtime.repo.upsert_product(
            product_id=body.id,
            business_profile_id=body.business_profile_id,
            name=body.name,
            tagline=body.tagline,
            description=body.description,
            pricing=body.pricing,
            key_benefits=body.key_benefits,
            differentiators=body.differentiators,
            offer_entry=body.offer_entry,
        )
        return {"product": prod}

    @api.delete("/products/{product_id}")
    async def delete_product(product_id: str):
        deleted = await runtime.repo.delete_product(product_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Product not found")
        return {"deleted": True, "product_id": product_id}

    @api.post("/products/{product_id}/generate-icp")
    async def generate_product_icp(product_id: str):
        try:
            res = await runtime.workflows.run_product_icp_generation(product_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if res.get("status") == "queued_ollama_unavailable":
            return JSONResponse(status_code=202, content=res)
        return res

    # ── Prospects, Local Docs & Isolated Online Collector ────────────────

    @api.get("/prospects")
    async def list_prospects(product_id: str | None = None):
        return {"prospects": await runtime.repo.list_prospects(product_id=product_id)}

    @api.get("/prospects/{prospect_id}")
    async def get_prospect(prospect_id: str, product_id: str | None = None):
        prosp = await runtime.repo.get_prospect(prospect_id, product_id=product_id)
        if not prosp:
            raise HTTPException(status_code=404, detail="Prospect not found")
        return {"prospect": prosp}

    @api.post("/prospects")
    async def save_prospect(body: ProspectIn):
        prosp = await runtime.repo.upsert_prospect(
            prospect_id=body.id,
            company_name=body.company_name,
            domain=body.domain,
            website=body.website,
            industry=body.industry,
            company_size=body.company_size,
            location=body.location,
            contact_name=body.contact_name,
            contact_title=body.contact_title,
            contact_email=body.contact_email,
            source=body.source,
            notes=body.notes,
        )
        return {"prospect": prosp}

    @api.post("/prospects/{prospect_id}/documents")
    async def add_prospect_doc(prospect_id: str, body: ProspectDocIn):
        prosp = await runtime.repo.get_prospect(prospect_id)
        if not prosp:
            raise HTTPException(status_code=404, detail="Prospect not found")
        doc = await runtime.repo.add_prospect_document(
            prospect_id=prospect_id,
            title=body.title,
            raw_text=body.raw_text,
            source_url=body.source_url,
            collector_type=body.collector_type,
            extracted_facts=body.extracted_facts,
        )
        return {"document": doc}

    @api.post("/prospects/{prospect_id}/collect-web")
    async def collect_prospect_web(prospect_id: str, body: WebCollectIn):
        """Optional ONLINE public-web collector (Scrapy / BS4 / Playwright).

        Strictly isolated from local AI inference. Saves public HTML/text into
        SQLite so subsequent AI workflows operate 100% offline.
        """
        prosp = await runtime.repo.get_prospect(prospect_id)
        if not prosp:
            raise HTTPException(status_code=404, detail="Prospect not found")
        try:
            collected = await collect_public_url(body.url, method=body.method)
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=(
                    f"Public-web collection failed ({body.method}): {exc}. "
                    "Note: fresh external web scraping requires internet connectivity; "
                    "local AI workflows on stored documents continue working offline."
                ),
            ) from exc
        doc = await runtime.repo.add_prospect_document(
            prospect_id=prospect_id,
            title=collected["title"],
            raw_text=collected["raw_text"],
            source_url=collected["source_url"],
            collector_type=collected["collector_type"],
            extracted_facts=collected["extracted_facts"],
        )
        return {"collected": True, "requires_internet": True, "document": doc}

    # ── Prospect Local-AI Workflows (#3, #4, #5, #6, #7) ─────────────────

    @api.post("/workflows/prospect/{step}")
    async def run_prospect_workflow(step: str, body: ProspectWorkflowIn):
        valid_steps = {"full", "research", "signals", "problem_statement", "score", "email"}
        if step not in valid_steps:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid step '{step}'. Valid steps: {sorted(valid_steps)}",
            )
        try:
            res = await runtime.workflows.run_prospect_workflow(
                product_id=body.product_id,
                prospect_id=body.prospect_id,
                step=step,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        # Trim heavy fields for clean JSON response
        clean = {
            k: v
            for k, v in res.items()
            if k not in ("documents", "business_record")
        }
        if clean.get("status") == "queued_ollama_unavailable":
            return JSONResponse(status_code=202, content=clean)
        return clean

    @api.post("/workflows/deterministic-score/{product_id}")
    async def deterministic_score_all(product_id: str):
        """Deterministic non-LLM scoring across all prospects (works even when Ollama is stopped)."""
        product = await runtime.repo.get_product(product_id)
        if not product:
            raise HTTPException(status_code=404, detail="Product not found")
        icp_emb = await runtime.repo.get_product_icp_embedding(product_id)
        prospects = await runtime.repo.list_prospects(product_id=product_id)
        scored = []
        for p in prospects:
            full = await runtime.repo.get_prospect(p["id"], product_id=product_id)
            if not full:
                continue
            prev_signals = (full.get("intelligence") or {}).get("buying_signals") or []
            res = await asyncio.to_thread(
                score_prospect_deterministic,
                product=product,
                prospect=full,
                documents=full.get("documents") or [],
                buying_signals=prev_signals,
                llm_qualification_pts=0,
                icp_embedding=icp_emb or None,
                embedding_engine=runtime.embeddings,
            )
            await runtime.repo.save_prospect_intelligence(
                product_id,
                full["id"],
                score_total=res["score_total"],
                score_breakdown=res["score_breakdown"],
                priority_tier=res["priority_tier"],
                generation_mode="deterministic_non_llm",
                model_used="deterministic+embeddings",
            )
            scored.append({"prospect_id": full["id"], "company_name": full["company_name"], **res})
        scored.sort(key=lambda x: x["score_total"], reverse=True)
        return {"product_id": product_id, "mode": "deterministic_non_llm", "results": scored}

    # ── Outreach Drafts ──────────────────────────────────────────────────

    @api.get("/drafts")
    async def list_drafts(product_id: str | None = None, prospect_id: str | None = None):
        return {
            "drafts": await runtime.repo.list_outreach_drafts(
                product_id=product_id, prospect_id=prospect_id
            )
        }

    @api.patch("/drafts/{draft_id}/status")
    async def patch_draft_status(draft_id: str, body: DraftStatusIn):
        if body.status not in ("draft", "approved", "simulated_sent"):
            raise HTTPException(status_code=400, detail="Invalid draft status")
        draft = await runtime.repo.update_draft_status(draft_id, body.status)
        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")
        return {"draft": draft}

    # ── Sample Conversations & Reply Classification (Workflow #8) ────────

    @api.get("/conversations")
    async def list_conversations(product_id: str | None = None):
        return {"conversations": await runtime.repo.list_conversations(product_id=product_id)}

    @api.post("/conversations")
    async def save_conversation(body: ConversationIn):
        conv = await runtime.repo.upsert_conversation(
            conversation_id=body.id,
            product_id=body.product_id,
            prospect_id=body.prospect_id,
            prospect_name=body.prospect_name,
            prospect_company=body.prospect_company,
            subject=body.subject,
            messages=[m.model_dump() for m in body.messages],
        )
        return {"conversation": conv}

    @api.post("/conversations/{conversation_id}/classify")
    async def classify_conversation(conversation_id: str):
        try:
            res = await runtime.workflows.run_reply_classification(conversation_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if res.get("status") == "queued_ollama_unavailable":
            return JSONResponse(status_code=202, content=res)
        return res

    app.include_router(api)

    # ── Serve Offline-Safe React Frontend Build ──────────────────────────
    if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            candidate = FRONTEND_DIST / full_path
            if full_path and candidate.exists() and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(FRONTEND_DIST / "index.html"))
    else:
        @app.get("/", include_in_schema=False)
        async def root_notice():
            return HTMLResponse(
                "<h2>Harvey Local Multi-Product AI Sales Agent API is running.</h2>"
                "<p>Visit <a href='/docs'>/docs</a> for OpenAPI docs, or build the React dashboard in <code>frontend/</code>.</p>"
            )

    return app


app = create_app()
