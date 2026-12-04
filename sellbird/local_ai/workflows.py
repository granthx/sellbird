"""LangGraph multi-product local AI sales workflows.

Implements all 8 mandatory offline local-AI workflows using LangGraph StateGraphs
and audited local Ollama (Qwen3) + local Sentence-Transformers over SQLite:

1. Business profile generation from locally stored company information.
2. Product-specific ICP generation.
3. Prospect research from previously downloaded / locally stored data.
4. Buying-signal classification (product-specific).
5. Problem statement generation (product-specific).
6. Personalised sales email generation (evidence-grounded, product-specific).
7. Hybrid prospect scoring & prioritisation (rule + local embeddings + signals + LLM).
8. Reply classification using sample conversations.

Failure Handling (Section 6):
- If Ollama is unreachable or missing the requested model, NO cloud API is ever
  called. Workflows cleanly return deterministic fallback outputs where possible
  and enqueue a deferred job in SQLite (`ai_task_queue`) for automatic retry once
  Ollama is back online.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from sellbird.local_ai.deterministic import (
    classify_reply_deterministic,
    classify_signals_deterministic,
    score_prospect_deterministic,
)
from sellbird.local_ai.embeddings import LocalEmbeddingEngine, get_embedding_engine
from sellbird.local_ai.ollama_client import LocalOllamaClient
from sellbird.local_ai.policy import OllamaUnavailableError
from sellbird.local_ai.repository import LocalSalesRepository

logger = logging.getLogger("sellbird.local_ai.workflows")


def _as_list(val: Any) -> list[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if isinstance(val, str) and val.strip():
        return [val.strip()]
    return []


# ── Graph States ─────────────────────────────────────────────────────────

class BusinessProfileState(TypedDict, total=False):
    run_id: str
    profile_id: str
    business_record: dict[str, Any]
    generated_profile: dict[str, Any]
    model_used: str
    status: str
    queued_task_id: str
    error: str
    recovery_hint: str


class ProductICPState(TypedDict, total=False):
    run_id: str
    product_id: str
    business_record: dict[str, Any]
    product: dict[str, Any]
    icp_data: dict[str, Any]
    embedding: list[float]
    model_used: str
    status: str
    queued_task_id: str
    error: str
    recovery_hint: str


class ProspectWorkflowState(TypedDict, total=False):
    run_id: str
    product_id: str
    prospect_id: str
    step: str  # "full" | "research" | "signals" | "problem_statement" | "score" | "email"
    product: dict[str, Any]
    business_record: dict[str, Any]
    prospect: dict[str, Any]
    documents: list[dict[str, Any]]
    ollama_ready: bool
    ollama_error: str
    recovery_hint: str
    research_brief: dict[str, Any]
    buying_signals: list[dict[str, Any]]
    problem_statement: dict[str, Any]
    score_result: dict[str, Any]
    outreach_draft: dict[str, Any]
    model_used: str
    generation_mode: str
    status: str
    queued_task_id: str


class ReplyClassificationState(TypedDict, total=False):
    run_id: str
    conversation_id: str
    conversation: dict[str, Any]
    product: dict[str, Any]
    ollama_ready: bool
    ollama_error: str
    recovery_hint: str
    classification: dict[str, Any]
    status: str
    queued_task_id: str


class LocalSalesWorkflowEngine:
    """Orchestrates all 8 offline multi-product sales workflows via LangGraph."""

    def __init__(
        self,
        repo: LocalSalesRepository,
        ollama: LocalOllamaClient,
        embeddings: LocalEmbeddingEngine | None = None,
    ):
        self.repo = repo
        self.ollama = ollama
        self.embeddings = embeddings or get_embedding_engine()
        self._business_graph = self._build_business_profile_graph()
        self._icp_graph = self._build_product_icp_graph()
        self._prospect_graph = self._build_prospect_graph()
        self._reply_graph = self._build_reply_graph()

    # ── Workflow #1: Business Profile Generation ─────────────────────────

    def _build_business_profile_graph(self):
        async def load_node(state: BusinessProfileState) -> BusinessProfileState:
            record = await self.repo.get_business_profile(state.get("profile_id"))
            if not record:
                raise ValueError("No business profile data stored locally yet.")
            return {"business_record": record, "profile_id": record["id"]}

        async def generate_node(state: BusinessProfileState) -> BusinessProfileState:
            rec = state["business_record"]
            docs_text = "\n\n".join(
                f"### {d.get('title', 'Company Document')}\n{d.get('content', '')}"
                for d in rec.get("raw_documents", [])
            )
            prompt = (
                "You are a B2B revenue strategist analyzing locally stored company information.\n"
                "Generate a structured Business Profile grounded ONLY in the company documents below.\n\n"
                f"Company Name: {rec.get('company_name')}\n"
                f"Website: {rec.get('website')}\n\n"
                f"Local Company Documents:\n{docs_text[:6000]}\n\n"
                "Return ONLY valid JSON with keys:\n"
                '{\n'
                '  "summary": "2-3 sentence executive summary of the company",\n'
                '  "mission": "clear mission statement",\n'
                '  "value_proposition": "core value proposition",\n'
                '  "core_capabilities": ["list of 3-5 concrete capabilities"],\n'
                '  "target_market": "who the company serves overall",\n'
                '  "proof_points": ["concrete metrics, certifications, or customer outcomes from docs"],\n'
                '  "brand_voice": "tone and style guidance for sales outreach"\n'
                "}"
            )
            try:
                parsed, meta = await self.ollama.invoke_json(
                    prompt,
                    system_prompt="You are a concise, factual B2B sales analyst. Output valid JSON only.",
                    workflow_type="business_profile_generation",
                    node_name="generate_profile_llm",
                    run_id=state["run_id"],
                )
            except OllamaUnavailableError as exc:
                task = await self.repo.enqueue_task(
                    workflow_type="business_profile_generation",
                    payload={"profile_id": rec["id"]},
                    error_message=str(exc),
                )
                return {
                    "status": "queued_ollama_unavailable",
                    "queued_task_id": task["id"],
                    "error": str(exc),
                    "recovery_hint": exc.recovery_hint,
                }

            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object for business profile")

            profile = {
                "summary": str(parsed.get("summary") or "").strip(),
                "mission": str(parsed.get("mission") or "").strip(),
                "value_proposition": str(parsed.get("value_proposition") or "").strip(),
                "core_capabilities": _as_list(parsed.get("core_capabilities")),
                "target_market": str(parsed.get("target_market") or "").strip(),
                "proof_points": _as_list(parsed.get("proof_points")),
                "brand_voice": str(parsed.get("brand_voice") or "").strip(),
            }
            updated = await self.repo.upsert_business_profile(
                profile_id=rec["id"],
                company_name=rec["company_name"],
                website=rec["website"],
                raw_documents=rec["raw_documents"],
                generated_profile=profile,
                model_used=meta["model"],
            )
            return {
                "business_record": updated,
                "generated_profile": profile,
                "model_used": meta["model"],
                "status": "completed",
            }

        g = StateGraph(BusinessProfileState)
        g.add_node("load_local_docs", load_node)
        g.add_node("generate_profile", generate_node)
        g.add_edge(START, "load_local_docs")
        g.add_edge("load_local_docs", "generate_profile")
        g.add_edge("generate_profile", END)
        return g.compile()

    async def run_business_profile_generation(self, profile_id: str | None = None) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        out = await self._business_graph.ainvoke(
            {"run_id": run_id, "profile_id": profile_id or ""}
        )
        return dict(out)

    # ── Workflow #2: Product-Specific ICP Generation ─────────────────────

    def _build_product_icp_graph(self):
        async def load_node(state: ProductICPState) -> ProductICPState:
            product = await self.repo.get_product(state["product_id"])
            if not product:
                raise ValueError(f"Product '{state['product_id']}' not found.")
            biz = await self.repo.get_business_profile(product.get("business_profile_id") or None)
            return {"product": product, "business_record": biz or {}}

        async def generate_icp_node(state: ProductICPState) -> ProductICPState:
            product = state["product"]
            biz = state.get("business_record") or {}
            biz_summary = (biz.get("generated_profile") or {}).get("summary") or biz.get("company_name", "")

            prompt = (
                "Generate a precise, actionable Ideal Customer Profile (ICP) specifically for this ONE product.\n"
                "Do not confuse it with other products; tailor industries, buyer titles, pain points, and buying triggers strictly to this product.\n\n"
                f"Seller Company: {biz.get('company_name', '')}\n"
                f"Company Context: {biz_summary}\n\n"
                f"Product Name: {product['name']}\n"
                f"Tagline: {product.get('tagline', '')}\n"
                f"Description: {product.get('description', '')}\n"
                f"Pricing: {product.get('pricing', '')}\n"
                f"Key Benefits: {json.dumps(product.get('key_benefits', []))}\n"
                f"Differentiators: {json.dumps(product.get('differentiators', []))}\n"
                f"Entry Offer: {product.get('offer_entry', '')}\n\n"
                "Return ONLY valid JSON with exact keys:\n"
                '{\n'
                '  "icp_summary": "2-sentence summary of the ideal customer for this product",\n'
                '  "target_industries": ["3-5 specific industries"],\n'
                '  "company_sizes": ["e.g. 50-500 employees", "Series A-C"],\n'
                '  "decision_maker_titles": ["4-6 exact buyer job titles, e.g. VP of Engineering, CTO, CISO"],\n'
                '  "pain_points": ["4-5 concrete problems this product solves"],\n'
                '  "buying_triggers": ["4-5 observable buying signals indicating urgent need"],\n'
                '  "disqualifiers": ["2-4 anti-ICP disqualifiers"]\n'
                "}"
            )
            try:
                parsed, meta = await self.ollama.invoke_json(
                    prompt,
                    system_prompt="You are a B2B ICP architect. Output strictly valid JSON.",
                    workflow_type="product_icp_generation",
                    node_name="generate_icp_llm",
                    product_id=product["id"],
                    run_id=state["run_id"],
                )
            except OllamaUnavailableError as exc:
                task = await self.repo.enqueue_task(
                    workflow_type="product_icp_generation",
                    product_id=product["id"],
                    error_message=str(exc),
                )
                return {
                    "status": "queued_ollama_unavailable",
                    "queued_task_id": task["id"],
                    "error": str(exc),
                    "recovery_hint": exc.recovery_hint,
                }

            if not isinstance(parsed, dict):
                raise ValueError("Expected JSON object for product ICP")

            titles = (
                _as_list(parsed.get("decision_maker_titles"))
                or _as_list(parsed.get("buyer_titles"))
                or _as_list(parsed.get("target_titles"))
                or _as_list(parsed.get("buyer_personas"))
            )
            icp_data = {
                "icp_summary": str(parsed.get("icp_summary") or "").strip(),
                "target_industries": _as_list(parsed.get("target_industries")),
                "company_sizes": _as_list(parsed.get("company_sizes")),
                "decision_maker_titles": titles,
                "pain_points": _as_list(parsed.get("pain_points")),
                "buying_triggers": _as_list(parsed.get("buying_triggers")),
                "disqualifiers": _as_list(parsed.get("disqualifiers")),
            }
            return {
                "icp_data": icp_data,
                "model_used": meta["model"],
                "status": "generated",
            }

        async def embed_and_persist_node(state: ProductICPState) -> ProductICPState:
            if state.get("status") == "queued_ollama_unavailable":
                return {}
            product = state["product"]
            icp = state["icp_data"]
            icp_text = "\n".join(
                [
                    product["name"],
                    product.get("description", ""),
                    icp["icp_summary"],
                    " ".join(icp["target_industries"]),
                    " ".join(icp["decision_maker_titles"]),
                    " ".join(icp["pain_points"]),
                    " ".join(icp["buying_triggers"]),
                ]
            )
            vec = await asyncio.to_thread(self.embeddings.embed_text, icp_text)
            updated = await self.repo.save_product_icp(
                product["id"],
                icp_summary=icp["icp_summary"],
                target_industries=icp["target_industries"],
                company_sizes=icp["company_sizes"],
                decision_maker_titles=icp["decision_maker_titles"],
                pain_points=icp["pain_points"],
                buying_triggers=icp["buying_triggers"],
                disqualifiers=icp["disqualifiers"],
                embedding=vec,
                model_used=state["model_used"],
                generation_mode="local_llm",
            )
            return {"product": updated, "embedding": vec, "status": "completed"}

        g = StateGraph(ProductICPState)
        g.add_node("load_context", load_node)
        g.add_node("generate_icp", generate_icp_node)
        g.add_node("embed_and_persist", embed_and_persist_node)
        g.add_edge(START, "load_context")
        g.add_edge("load_context", "generate_icp")
        g.add_edge("generate_icp", "embed_and_persist")
        g.add_edge("embed_and_persist", END)
        return g.compile()

    async def run_product_icp_generation(self, product_id: str) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        out = await self._icp_graph.ainvoke({"run_id": run_id, "product_id": product_id})
        out.pop("embedding", None)
        return dict(out)

    # ── Workflows #3–#7: Prospect Intelligence & Outreach Graph ──────────

    def _build_prospect_graph(self):
        async def load_local_data_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = await self.repo.get_product(state["product_id"])
            if not product:
                raise ValueError(f"Product '{state['product_id']}' not found.")
            prospect = await self.repo.get_prospect(state["prospect_id"], product_id=product["id"])
            if not prospect:
                raise ValueError(f"Prospect '{state['prospect_id']}' not found.")
            biz = await self.repo.get_business_profile(product.get("business_profile_id") or None)
            prev = prospect.get("intelligence") or {}
            health = await self.ollama.check_health()
            return {
                "product": product,
                "business_record": biz or {},
                "prospect": prospect,
                "documents": prospect.get("documents") or [],
                "research_brief": prev.get("research_brief") or {},
                "buying_signals": prev.get("buying_signals") or [],
                "problem_statement": prev.get("problem_statement") or {},
                "ollama_ready": bool(health["available"] and health["active_model_installed"]),
                "ollama_error": health.get("error", ""),
                "recovery_hint": health.get("recovery_hint", ""),
            }

        def route_on_health(state: ProspectWorkflowState) -> str:
            if not state.get("ollama_ready"):
                return "offline_fallback"
            step = state.get("step", "full")
            if step in ("full", "research"):
                return "research"
            if step == "signals":
                return "signals"
            if step == "problem_statement":
                return "problem_statement"
            if step == "score":
                return "score"
            if step == "email":
                return "email"
            return "research"

        def _docs_block(prospect: dict[str, Any], docs: list[dict[str, Any]]) -> str:
            lines = [
                f"Company: {prospect['company_name']} ({prospect.get('domain', '')})",
                f"Industry: {prospect.get('industry', '')} | Size: {prospect.get('company_size', '')} | Location: {prospect.get('location', '')}",
                f"Contact: {prospect.get('contact_name', '')} — {prospect.get('contact_title', '')} ({prospect.get('contact_email', '')})",
            ]
            if prospect.get("notes"):
                lines.append(f"Notes: {prospect['notes']}")
            for idx, d in enumerate(docs, start=1):
                lines.append(
                    f"\n[Local Document {idx}: {d.get('title', 'Snapshot')} | source={d.get('collector_type', 'local')}]\n"
                    f"{d.get('raw_text', '')[:2500]}"
                )
            return "\n".join(lines)[:7500]

        async def research_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = state["product"]
            prospect = state["prospect"]
            docs_str = _docs_block(prospect, state["documents"])
            prompt = (
                "Conduct factual prospect research using ONLY the locally stored documents below. "
                "Do not invent facts not present in the local data.\n\n"
                f"Target Product Context: {product['name']} — {product.get('tagline', '')}\n\n"
                f"Locally Stored Prospect Data:\n{docs_str}\n\n"
                "Return ONLY valid JSON:\n"
                '{\n'
                '  "company_overview": "2-3 sentence summary grounded in local docs",\n'
                '  "tech_stack_observed": ["technologies mentioned in local docs"],\n'
                '  "recent_initiatives": ["hiring, launches, migrations, or expansions mentioned"],\n'
                '  "key_facts": ["4-6 concise verifiable facts quoted/paraphrased from local docs"],\n'
                '  "decision_maker_context": "role focus and likely priorities of the contact"\n'
                "}"
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You are a meticulous B2B sales researcher working strictly on local data. Output JSON only.",
                workflow_type="prospect_research",
                node_name="research_node",
                product_id=product["id"],
                prospect_id=prospect["id"],
                run_id=state["run_id"],
            )
            brief = {
                "company_overview": str((parsed or {}).get("company_overview") or "").strip(),
                "tech_stack_observed": _as_list((parsed or {}).get("tech_stack_observed")),
                "recent_initiatives": _as_list((parsed or {}).get("recent_initiatives")),
                "key_facts": _as_list((parsed or {}).get("key_facts")),
                "decision_maker_context": str((parsed or {}).get("decision_maker_context") or "").strip(),
            }
            await self.repo.save_prospect_intelligence(
                product["id"],
                prospect["id"],
                research_brief=brief,
                generation_mode="local_llm",
                model_used=meta["model"],
            )
            return {
                "research_brief": brief,
                "model_used": meta["model"],
                "generation_mode": "local_llm",
                "status": "completed",
            }

        async def signals_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = state["product"]
            prospect = state["prospect"]
            icp = product.get("icp") or {}
            docs_str = _docs_block(prospect, state["documents"])
            research_str = json.dumps(state.get("research_brief") or {}, ensure_ascii=False)
            prompt = (
                "Classify concrete buying signals for this prospect specifically for the selected product.\n"
                "Every signal MUST cite real evidence from the local documents or research brief.\n\n"
                f"Product: {product['name']} — {product.get('description', '')}\n"
                f"Product ICP Buying Triggers: {json.dumps(icp.get('buying_triggers', []))}\n"
                f"Product ICP Pain Points: {json.dumps(icp.get('pain_points', []))}\n\n"
                f"Research Brief: {research_str[:2500]}\n"
                f"Local Prospect Data:\n{docs_str[:4500]}\n\n"
                "Return ONLY valid JSON:\n"
                '{\n'
                '  "signals": [\n'
                '    {\n'
                '      "category": "hiring_expansion|compliance_pressure|tech_stack_gap|growth_funding|operational_bottleneck|leadership_change",\n'
                '      "label": "short descriptive signal title",\n'
                '      "strength": "high|medium|low",\n'
                '      "confidence": 0.85,\n'
                '      "evidence": "specific fact from local docs",\n'
                '      "relevance": "why this signal indicates need for this specific product"\n'
                '    }\n'
                '  ]\n'
                "}"
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You classify B2B buying signals strictly from local evidence. Output JSON only.",
                workflow_type="buying_signal_classification",
                node_name="buying_signals_node",
                product_id=product["id"],
                prospect_id=prospect["id"],
                run_id=state["run_id"],
            )
            raw_list = parsed.get("signals", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
            signals = []
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                signals.append(
                    {
                        "category": str(item.get("category") or "operational_bottleneck").strip(),
                        "label": str(item.get("label") or "Observed signal").strip(),
                        "strength": str(item.get("strength") or "medium").lower().strip(),
                        "confidence": round(float(item.get("confidence") or 0.75), 2),
                        "evidence": str(item.get("evidence") or "").strip(),
                        "relevance": str(item.get("relevance") or "").strip(),
                    }
                )
            await self.repo.save_prospect_intelligence(
                product["id"],
                prospect["id"],
                buying_signals=signals,
                generation_mode="local_llm",
                model_used=meta["model"],
            )
            return {
                "buying_signals": signals,
                "model_used": meta["model"],
                "generation_mode": "local_llm",
                "status": "completed",
            }

        async def problem_statement_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = state["product"]
            prospect = state["prospect"]
            prompt = (
                "Synthesize a sharp, prospect-specific Problem Statement connecting this prospect's "
                "verified local evidence and buying signals to the specific product being sold.\n\n"
                f"Product: {product['name']} — {product.get('description', '')}\n"
                f"Key Benefits: {json.dumps(product.get('key_benefits', []))}\n"
                f"Prospect: {prospect['company_name']} ({prospect.get('industry', '')}, {prospect.get('company_size', '')})\n"
                f"Contact: {prospect.get('contact_name', '')} ({prospect.get('contact_title', '')})\n"
                f"Research Brief: {json.dumps(state.get('research_brief') or {}, ensure_ascii=False)[:2200]}\n"
                f"Buying Signals: {json.dumps(state.get('buying_signals') or [], ensure_ascii=False)[:2200]}\n\n"
                "Return ONLY valid JSON:\n"
                '{\n'
                '  "headline": "concise 1-line problem headline",\n'
                '  "problem_statement": "2-3 sentence specific problem statement grounded in their evidence",\n'
                '  "business_impact": "quantifiable or operational cost of inaction",\n'
                '  "product_fit_angle": "how this exact product solves the problem",\n'
                '  "supporting_evidence": ["2-3 concrete facts cited"]\n'
                "}"
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You write crisp, evidence-backed B2B problem statements. Output JSON only.",
                workflow_type="problem_statement_generation",
                node_name="problem_statement_node",
                product_id=product["id"],
                prospect_id=prospect["id"],
                run_id=state["run_id"],
            )
            ps = {
                "headline": str((parsed or {}).get("headline") or "").strip(),
                "problem_statement": str((parsed or {}).get("problem_statement") or "").strip(),
                "business_impact": str((parsed or {}).get("business_impact") or "").strip(),
                "product_fit_angle": str((parsed or {}).get("product_fit_angle") or "").strip(),
                "supporting_evidence": _as_list((parsed or {}).get("supporting_evidence")),
            }
            await self.repo.save_prospect_intelligence(
                product["id"],
                prospect["id"],
                problem_statement=ps,
                generation_mode="local_llm",
                model_used=meta["model"],
            )
            return {
                "problem_statement": ps,
                "model_used": meta["model"],
                "generation_mode": "local_llm",
                "status": "completed",
            }

        async def scoring_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = state["product"]
            prospect = state["prospect"]
            icp = product.get("icp") or {}
            prompt = (
                "Evaluate this prospect's qualification fit for this specific product on a 0-15 bonus scale "
                "(where 0 = poor fit / disqualified, 8 = moderate fit, 15 = ideal immediate buyer).\n\n"
                f"Product: {product['name']} — {product.get('tagline', '')}\n"
                f"ICP Summary: {icp.get('icp_summary', '')}\n"
                f"Disqualifiers: {json.dumps(icp.get('disqualifiers', []))}\n"
                f"Prospect: {prospect['company_name']} ({prospect.get('industry', '')}, {prospect.get('company_size', '')}, {prospect.get('contact_title', '')})\n"
                f"Buying Signals: {json.dumps(state.get('buying_signals') or [], ensure_ascii=False)[:1800]}\n"
                f"Problem Statement: {json.dumps(state.get('problem_statement') or {}, ensure_ascii=False)[:1200]}\n\n"
                'Return ONLY valid JSON: {"qualification_points": 0..15, "rationale": "1-2 sentence explanation"}'
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You are a disciplined B2B qualification scorer. Output JSON only.",
                workflow_type="prospect_scoring",
                node_name="scoring_node",
                product_id=product["id"],
                prospect_id=prospect["id"],
                run_id=state["run_id"],
            )
            llm_pts = int((parsed or {}).get("qualification_points") or 0)
            rationale = str((parsed or {}).get("rationale") or "").strip()
            icp_emb = await self.repo.get_product_icp_embedding(product["id"])
            score_res = await asyncio.to_thread(
                score_prospect_deterministic,
                product=product,
                prospect=prospect,
                documents=state["documents"],
                buying_signals=state.get("buying_signals") or [],
                llm_qualification_pts=llm_pts,
                llm_rationale=rationale,
                icp_embedding=icp_emb or None,
                embedding_engine=self.embeddings,
            )
            await self.repo.save_prospect_intelligence(
                product["id"],
                prospect["id"],
                score_total=score_res["score_total"],
                score_breakdown=score_res["score_breakdown"],
                priority_tier=score_res["priority_tier"],
                generation_mode="local_llm",
                model_used=meta["model"],
            )
            return {
                "score_result": score_res,
                "model_used": meta["model"],
                "generation_mode": "local_llm",
                "status": "completed",
            }

        async def email_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            product = state["product"]
            prospect = state["prospect"]
            biz = state.get("business_record") or {}
            offer = product.get("offer_entry") or f"a quick tailored walkthrough of {product['name']}"
            prompt = (
                "Write a concise, high-converting, evidence-grounded cold outreach email (under 130 words) "
                "from our company to this prospect for the selected product.\n"
                "Rules:\n"
                "- Open with ONE concrete observation grounded strictly in the prospect's local research/signals.\n"
                "- Connect it to their specific problem statement and business impact.\n"
                "- End with the low-friction product entry offer (no generic 'pick your brain').\n"
                "- Never invent facts, customer names, or metrics not provided below.\n\n"
                f"Sender Company: {biz.get('company_name', 'Our Team')}\n"
                f"Product: {product['name']} — {product.get('description', '')}\n"
                f"Entry Offer: {offer}\n"
                f"Recipient: {prospect.get('contact_name', 'there')} ({prospect.get('contact_title', '')}) at {prospect['company_name']}\n"
                f"Research Brief: {json.dumps(state.get('research_brief') or {}, ensure_ascii=False)[:1800]}\n"
                f"Buying Signals: {json.dumps(state.get('buying_signals') or [], ensure_ascii=False)[:1800]}\n"
                f"Problem Statement: {json.dumps(state.get('problem_statement') or {}, ensure_ascii=False)[:1500]}\n\n"
                "Return ONLY valid JSON:\n"
                '{\n'
                '  "subject": "short, specific subject line (<= 8 words)",\n'
                '  "body": "plain-text personalised email body",\n'
                '  "evidence_citations": ["2-3 exact local facts used to personalise the email"]\n'
                "}"
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You are an elite B2B outbound copywriter who writes concise, factual emails. Output JSON only.",
                workflow_type="personalised_email_generation",
                node_name="email_node",
                product_id=product["id"],
                prospect_id=prospect["id"],
                run_id=state["run_id"],
            )
            subject = str((parsed or {}).get("subject") or f"Quick idea for {prospect['company_name']}").strip()
            body = str((parsed or {}).get("body") or "").strip()
            citations = _as_list((parsed or {}).get("evidence_citations"))
            draft = await self.repo.save_outreach_draft(
                product_id=product["id"],
                prospect_id=prospect["id"],
                subject=subject,
                body=body,
                evidence_citations=citations,
                offer_used=offer,
                model_used=meta["model"],
                generation_mode="local_llm",
            )
            return {
                "outreach_draft": draft,
                "model_used": meta["model"],
                "generation_mode": "local_llm",
                "status": "completed",
            }

        async def offline_fallback_node(state: ProspectWorkflowState) -> ProspectWorkflowState:
            """Ollama unavailable -> NO cloud fallback! Run deterministic scoring/signals & queue LLM job."""
            product = state["product"]
            prospect = state["prospect"]
            docs = state["documents"]
            step = state.get("step", "full")

            det_signals = await asyncio.to_thread(
                classify_signals_deterministic,
                product=product,
                prospect=prospect,
                documents=docs,
                embedding_engine=self.embeddings,
            )
            icp_emb = await self.repo.get_product_icp_embedding(product["id"])
            det_score = await asyncio.to_thread(
                score_prospect_deterministic,
                product=product,
                prospect=prospect,
                documents=docs,
                buying_signals=det_signals,
                llm_qualification_pts=0,
                icp_embedding=icp_emb or None,
                embedding_engine=self.embeddings,
            )
            await self.repo.save_prospect_intelligence(
                product["id"],
                prospect["id"],
                buying_signals=det_signals,
                score_total=det_score["score_total"],
                score_breakdown=det_score["score_breakdown"],
                priority_tier=det_score["priority_tier"],
                generation_mode="deterministic_fallback",
                model_used="deterministic+embeddings",
            )
            task = await self.repo.enqueue_task(
                workflow_type=f"prospect_{step}",
                product_id=product["id"],
                prospect_id=prospect["id"],
                payload={"step": step},
                error_message=state.get("ollama_error", "Local Ollama unavailable"),
            )
            return {
                "buying_signals": det_signals,
                "score_result": det_score,
                "generation_mode": "deterministic_fallback",
                "model_used": "deterministic+embeddings",
                "status": "queued_ollama_unavailable",
                "queued_task_id": task["id"],
            }

        def after_research(state: ProspectWorkflowState) -> str:
            return "signals" if state.get("step") == "full" else END

        def after_signals(state: ProspectWorkflowState) -> str:
            return "problem_statement" if state.get("step") == "full" else END

        def after_problem(state: ProspectWorkflowState) -> str:
            return "score" if state.get("step") == "full" else END

        def after_score(state: ProspectWorkflowState) -> str:
            return "email" if state.get("step") == "full" else END

        g = StateGraph(ProspectWorkflowState)
        g.add_node("load_local_data", load_local_data_node)
        g.add_node("research", research_node)
        g.add_node("signals", signals_node)
        g.add_node("problem_statement", problem_statement_node)
        g.add_node("score", scoring_node)
        g.add_node("email", email_node)
        g.add_node("offline_fallback", offline_fallback_node)

        g.add_edge(START, "load_local_data")
        g.add_conditional_edges(
            "load_local_data",
            route_on_health,
            {
                "research": "research",
                "signals": "signals",
                "problem_statement": "problem_statement",
                "score": "score",
                "email": "email",
                "offline_fallback": "offline_fallback",
            },
        )
        g.add_conditional_edges("research", after_research, {"signals": "signals", END: END})
        g.add_conditional_edges("signals", after_signals, {"problem_statement": "problem_statement", END: END})
        g.add_conditional_edges("problem_statement", after_problem, {"score": "score", END: END})
        g.add_conditional_edges("score", after_score, {"email": "email", END: END})
        g.add_edge("email", END)
        g.add_edge("offline_fallback", END)
        return g.compile()

    async def run_prospect_workflow(
        self, product_id: str, prospect_id: str, step: str = "full"
    ) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        try:
            out = await self._prospect_graph.ainvoke(
                {
                    "run_id": run_id,
                    "product_id": product_id,
                    "prospect_id": prospect_id,
                    "step": step,
                }
            )
            return dict(out)
        except OllamaUnavailableError as exc:
            # Handle mid-pipeline Ollama drop gracefully without silent cloud fallback
            task = await self.repo.enqueue_task(
                workflow_type=f"prospect_{step}",
                product_id=product_id,
                prospect_id=prospect_id,
                payload={"step": step},
                error_message=str(exc),
            )
            return {
                "run_id": run_id,
                "product_id": product_id,
                "prospect_id": prospect_id,
                "step": step,
                "status": "queued_ollama_unavailable",
                "queued_task_id": task["id"],
                "ollama_error": str(exc),
                "recovery_hint": exc.recovery_hint,
            }

    # ── Workflow #8: Reply Classification Graph ──────────────────────────

    def _build_reply_graph(self):
        async def load_conv_node(state: ReplyClassificationState) -> ReplyClassificationState:
            conv = await self.repo.get_conversation(state["conversation_id"])
            if not conv:
                raise ValueError(f"Conversation '{state['conversation_id']}' not found.")
            product = await self.repo.get_product(conv["product_id"]) or {}
            health = await self.ollama.check_health()
            return {
                "conversation": conv,
                "product": product,
                "ollama_ready": bool(health["available"] and health["active_model_installed"]),
                "ollama_error": health.get("error", ""),
                "recovery_hint": health.get("recovery_hint", ""),
            }

        def route_reply(state: ReplyClassificationState) -> str:
            return "classify_llm" if state.get("ollama_ready") else "classify_fallback"

        async def classify_llm_node(state: ReplyClassificationState) -> ReplyClassificationState:
            conv = state["conversation"]
            product = state.get("product") or {}
            thread_text = "\n".join(
                f"[{m.get('sender', 'unknown').upper()}]: {m.get('content', '')}"
                for m in conv.get("messages", [])
            )
            prompt = (
                "Classify the prospect's latest reply in this B2B sales conversation thread.\n\n"
                f"Product: {product.get('name', '')} — {product.get('tagline', '')}\n"
                f"Prospect: {conv.get('prospect_name', '')} at {conv.get('prospect_company', '')}\n"
                f"Subject: {conv.get('subject', '')}\n\n"
                f"Conversation Thread:\n{thread_text[:4000]}\n\n"
                "Return ONLY valid JSON:\n"
                '{\n'
                '  "classified_intent": "interested|objection|pricing_question|timing_later|not_interested|out_of_office|wrong_person",\n'
                '  "confidence": 0.9,\n'
                '  "sentiment": "positive|neutral|mixed|negative",\n'
                '  "recommended_stage": "initial_outreach|engaged|qualifying|presenting|negotiating|closing|closed_lost",\n'
                '  "key_points": ["1-3 key takeaways, questions, or objections from the reply"],\n'
                '  "suggested_reply": "short, helpful 2-4 sentence suggested next response"\n'
                "}"
            )
            parsed, meta = await self.ollama.invoke_json(
                prompt,
                system_prompt="You are a B2B sales reply analyst. Output strictly valid JSON.",
                workflow_type="reply_classification",
                node_name="classify_reply_llm",
                product_id=conv.get("product_id", ""),
                prospect_id=conv.get("prospect_id", ""),
                run_id=state["run_id"],
            )
            result = {
                "classified_intent": str((parsed or {}).get("classified_intent") or "objection").strip().lower(),
                "confidence": round(float((parsed or {}).get("confidence") or 0.85), 2),
                "sentiment": str((parsed or {}).get("sentiment") or "neutral").strip().lower(),
                "recommended_stage": str((parsed or {}).get("recommended_stage") or "qualifying").strip().lower(),
                "key_points": _as_list((parsed or {}).get("key_points")),
                "suggested_reply": str((parsed or {}).get("suggested_reply") or "").strip(),
                "model_used": meta["model"],
                "generation_mode": "local_llm",
            }
            updated = await self.repo.save_conversation_classification(conv["id"], **result)
            return {"conversation": updated or conv, "classification": result, "status": "completed"}

        async def classify_fallback_node(state: ReplyClassificationState) -> ReplyClassificationState:
            conv = state["conversation"]
            det = classify_reply_deterministic(conv.get("messages", []))
            updated = await self.repo.save_conversation_classification(conv["id"], **det)
            task = await self.repo.enqueue_task(
                workflow_type="reply_classification",
                product_id=conv.get("product_id", ""),
                prospect_id=conv.get("prospect_id", ""),
                conversation_id=conv["id"],
                error_message=state.get("ollama_error", "Local Ollama unavailable"),
            )
            return {
                "conversation": updated or conv,
                "classification": det,
                "status": "queued_ollama_unavailable",
                "queued_task_id": task["id"],
            }

        g = StateGraph(ReplyClassificationState)
        g.add_node("load_conv", load_conv_node)
        g.add_node("classify_llm", classify_llm_node)
        g.add_node("classify_fallback", classify_fallback_node)
        g.add_edge(START, "load_conv")
        g.add_conditional_edges(
            "load_conv",
            route_reply,
            {"classify_llm": "classify_llm", "classify_fallback": "classify_fallback"},
        )
        g.add_edge("classify_llm", END)
        g.add_edge("classify_fallback", END)
        return g.compile()

    async def run_reply_classification(self, conversation_id: str) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        out = await self._reply_graph.ainvoke(
            {"run_id": run_id, "conversation_id": conversation_id}
        )
        return dict(out)
