"""SQLite repository for Local Multi-Product Harvey AI Sales Agent.

Reuses Harvey's `StateManager` database (`data/sellbird.db`) and v24 schema
migration so all local data (business profiles, products, ICPs, prospects,
stored web snapshots, per-product intelligence, outreach drafts, sample
conversations, task queue, and local inference logs) lives in one offline
SQLite database.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

import aiosqlite

from sellbird.state import StateManager


def _new_id(prefix: str = "") -> str:
    raw = uuid.uuid4().hex[:12]
    return f"{prefix}_{raw}" if prefix else raw


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default


class LocalSalesRepository:
    """Async SQLite data layer for multi-product sales workflows."""

    def __init__(self, state: StateManager | None = None, db_path: str | None = None):
        self.state = state or StateManager(db_path=db_path)

    async def init(self) -> None:
        await self.state.init_db()

    def _connect(self):
        return self.state._connect()

    # ── Business Profiles ────────────────────────────────────────────────

    async def get_business_profile(self, profile_id: str | None = None) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            if profile_id:
                cur = await db.execute(
                    "SELECT * FROM business_profiles WHERE id = ?", (profile_id,)
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM business_profiles ORDER BY updated_at DESC LIMIT 1"
                )
            row = await cur.fetchone()
            return self._fmt_business_profile(row) if row else None

    async def upsert_business_profile(
        self,
        *,
        company_name: str,
        website: str = "",
        raw_documents: list[dict[str, Any]] | None = None,
        generated_profile: dict[str, Any] | None = None,
        model_used: str = "",
        profile_id: str | None = None,
    ) -> dict[str, Any]:
        existing = await self.get_business_profile(profile_id)
        pid = profile_id or (existing["id"] if existing else _new_id("biz"))
        now = _utcnow()
        docs = (
            raw_documents
            if raw_documents is not None
            else (existing["raw_documents"] if existing else [])
        )
        gen = (
            generated_profile
            if generated_profile is not None
            else (existing["generated_profile"] if existing else {})
        )
        used = model_used or (existing["model_used"] if existing else "")

        async with self._connect() as db:
            await db.execute(
                """INSERT INTO business_profiles
                   (id, company_name, website, raw_documents_json, generated_profile_json,
                    model_used, updated_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    company_name = excluded.company_name,
                    website = excluded.website,
                    raw_documents_json = excluded.raw_documents_json,
                    generated_profile_json = excluded.generated_profile_json,
                    model_used = excluded.model_used,
                    updated_at = excluded.updated_at""",
                (
                    pid,
                    company_name.strip(),
                    website.strip(),
                    json.dumps(docs, ensure_ascii=False),
                    json.dumps(gen, ensure_ascii=False),
                    used,
                    now,
                    now,
                ),
            )
            await db.commit()
        return await self.get_business_profile(pid)  # type: ignore[return-value]

    @staticmethod
    def _fmt_business_profile(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "company_name": d["company_name"],
            "website": d["website"],
            "raw_documents": _loads(d.get("raw_documents_json"), []),
            "generated_profile": _loads(d.get("generated_profile_json"), {}),
            "model_used": d.get("model_used", ""),
            "updated_at": d.get("updated_at", ""),
            "created_at": d.get("created_at", ""),
        }

    # ── Products & Product-Specific ICPs ─────────────────────────────────

    async def list_products(self) -> list[dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                """SELECT p.*, i.id AS icp_id, i.icp_summary, i.target_industries_json,
                          i.company_sizes_json, i.decision_maker_titles_json,
                          i.pain_points_json, i.buying_triggers_json, i.disqualifiers_json,
                          i.embedding_json AS icp_embedding_json, i.model_used AS icp_model_used,
                          i.generation_mode AS icp_generation_mode, i.updated_at AS icp_updated_at
                   FROM products p
                   LEFT JOIN product_icps i ON i.product_id = p.id
                   ORDER BY p.created_at ASC"""
            )
            rows = await cur.fetchall()
            return [self._fmt_product(r) for r in rows]

    async def get_product(self, product_id: str) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                """SELECT p.*, i.id AS icp_id, i.icp_summary, i.target_industries_json,
                          i.company_sizes_json, i.decision_maker_titles_json,
                          i.pain_points_json, i.buying_triggers_json, i.disqualifiers_json,
                          i.embedding_json AS icp_embedding_json, i.model_used AS icp_model_used,
                          i.generation_mode AS icp_generation_mode, i.updated_at AS icp_updated_at
                   FROM products p
                   LEFT JOIN product_icps i ON i.product_id = p.id
                   WHERE p.id = ?""",
                (product_id,),
            )
            row = await cur.fetchone()
            return self._fmt_product(row) if row else None

    async def upsert_product(
        self,
        *,
        name: str,
        tagline: str = "",
        description: str = "",
        pricing: str = "",
        key_benefits: list[str] | None = None,
        differentiators: list[str] | None = None,
        offer_entry: str = "",
        business_profile_id: str = "",
        status: str = "active",
        product_id: str | None = None,
    ) -> dict[str, Any]:
        pid = product_id or _new_id("prod")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO products
                   (id, business_profile_id, name, tagline, description, pricing,
                    key_benefits_json, differentiators_json, offer_entry, status,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    business_profile_id = excluded.business_profile_id,
                    name = excluded.name,
                    tagline = excluded.tagline,
                    description = excluded.description,
                    pricing = excluded.pricing,
                    key_benefits_json = excluded.key_benefits_json,
                    differentiators_json = excluded.differentiators_json,
                    offer_entry = excluded.offer_entry,
                    status = excluded.status,
                    updated_at = excluded.updated_at""",
                (
                    pid,
                    business_profile_id,
                    name.strip(),
                    tagline.strip(),
                    description.strip(),
                    pricing.strip(),
                    json.dumps(key_benefits or [], ensure_ascii=False),
                    json.dumps(differentiators or [], ensure_ascii=False),
                    offer_entry.strip(),
                    status,
                    now,
                    now,
                ),
            )
            await db.commit()
        return await self.get_product(pid)  # type: ignore[return-value]

    async def delete_product(self, product_id: str) -> bool:
        async with self._connect() as db:
            await db.execute("DELETE FROM product_icps WHERE product_id = ?", (product_id,))
            await db.execute("DELETE FROM product_prospect_intel WHERE product_id = ?", (product_id,))
            await db.execute("DELETE FROM outreach_drafts WHERE product_id = ?", (product_id,))
            await db.execute("DELETE FROM sample_conversations WHERE product_id = ?", (product_id,))
            cur = await db.execute("DELETE FROM products WHERE id = ?", (product_id,))
            await db.commit()
            return cur.rowcount > 0

    async def save_product_icp(
        self,
        product_id: str,
        *,
        icp_summary: str,
        target_industries: list[str],
        company_sizes: list[str],
        decision_maker_titles: list[str],
        pain_points: list[str],
        buying_triggers: list[str],
        disqualifiers: list[str],
        embedding: list[float] | None = None,
        model_used: str = "",
        generation_mode: str = "local_llm",
    ) -> dict[str, Any]:
        now = _utcnow()
        icp_id = _new_id("icp")
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO product_icps
                   (id, product_id, icp_summary, target_industries_json, company_sizes_json,
                    decision_maker_titles_json, pain_points_json, buying_triggers_json,
                    disqualifiers_json, embedding_json, model_used, generation_mode, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(product_id) DO UPDATE SET
                    icp_summary = excluded.icp_summary,
                    target_industries_json = excluded.target_industries_json,
                    company_sizes_json = excluded.company_sizes_json,
                    decision_maker_titles_json = excluded.decision_maker_titles_json,
                    pain_points_json = excluded.pain_points_json,
                    buying_triggers_json = excluded.buying_triggers_json,
                    disqualifiers_json = excluded.disqualifiers_json,
                    embedding_json = excluded.embedding_json,
                    model_used = excluded.model_used,
                    generation_mode = excluded.generation_mode,
                    updated_at = excluded.updated_at""",
                (
                    icp_id,
                    product_id,
                    icp_summary,
                    json.dumps(target_industries, ensure_ascii=False),
                    json.dumps(company_sizes, ensure_ascii=False),
                    json.dumps(decision_maker_titles, ensure_ascii=False),
                    json.dumps(pain_points, ensure_ascii=False),
                    json.dumps(buying_triggers, ensure_ascii=False),
                    json.dumps(disqualifiers, ensure_ascii=False),
                    json.dumps(embedding or []),
                    model_used,
                    generation_mode,
                    now,
                ),
            )
            await db.commit()
        return await self.get_product(product_id)  # type: ignore[return-value]

    @staticmethod
    def _fmt_product(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        icp = None
        if d.get("icp_id"):
            icp = {
                "id": d["icp_id"],
                "icp_summary": d.get("icp_summary", ""),
                "target_industries": _loads(d.get("target_industries_json"), []),
                "company_sizes": _loads(d.get("company_sizes_json"), []),
                "decision_maker_titles": _loads(d.get("decision_maker_titles_json"), []),
                "pain_points": _loads(d.get("pain_points_json"), []),
                "buying_triggers": _loads(d.get("buying_triggers_json"), []),
                "disqualifiers": _loads(d.get("disqualifiers_json"), []),
                "has_embedding": bool(_loads(d.get("icp_embedding_json"), [])),
                "model_used": d.get("icp_model_used", ""),
                "generation_mode": d.get("icp_generation_mode", "local_llm"),
                "updated_at": d.get("icp_updated_at", ""),
            }
        return {
            "id": d["id"],
            "business_profile_id": d.get("business_profile_id", ""),
            "name": d["name"],
            "tagline": d.get("tagline", ""),
            "description": d.get("description", ""),
            "pricing": d.get("pricing", ""),
            "key_benefits": _loads(d.get("key_benefits_json"), []),
            "differentiators": _loads(d.get("differentiators_json"), []),
            "offer_entry": d.get("offer_entry", ""),
            "status": d.get("status", "active"),
            "icp": icp,
            "created_at": d.get("created_at", ""),
            "updated_at": d.get("updated_at", ""),
        }

    async def get_product_icp_embedding(self, product_id: str) -> list[float]:
        async with self._connect() as db:
            cur = await db.execute(
                "SELECT embedding_json FROM product_icps WHERE product_id = ?", (product_id,)
            )
            row = await cur.fetchone()
            return _loads(row[0], []) if row else []

    # ── Prospects & Local Documents ──────────────────────────────────────

    async def list_prospects(self, product_id: str | None = None) -> list[dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            if product_id:
                cur = await db.execute(
                    """SELECT pa.*,
                              (SELECT COUNT(*) FROM prospect_documents pd WHERE pd.prospect_id = pa.id) AS doc_count,
                              ppi.research_brief_json, ppi.buying_signals_json,
                              ppi.problem_statement_json, ppi.score_total,
                              ppi.score_breakdown_json, ppi.priority_tier,
                              ppi.generation_mode AS intel_mode, ppi.model_used AS intel_model,
                              ppi.updated_at AS intel_updated_at
                       FROM prospect_accounts pa
                       LEFT JOIN product_prospect_intel ppi
                         ON ppi.prospect_id = pa.id AND ppi.product_id = ?
                       ORDER BY COALESCE(ppi.score_total, -1) DESC, pa.company_name ASC""",
                    (product_id,),
                )
            else:
                cur = await db.execute(
                    """SELECT pa.*,
                              (SELECT COUNT(*) FROM prospect_documents pd WHERE pd.prospect_id = pa.id) AS doc_count
                       FROM prospect_accounts pa
                       ORDER BY pa.company_name ASC"""
                )
            rows = await cur.fetchall()
            return [self._fmt_prospect(r, include_intel=bool(product_id)) for r in rows]

    async def get_prospect(
        self, prospect_id: str, product_id: str | None = None
    ) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            if product_id:
                cur = await db.execute(
                    """SELECT pa.*,
                              (SELECT COUNT(*) FROM prospect_documents pd WHERE pd.prospect_id = pa.id) AS doc_count,
                              ppi.research_brief_json, ppi.buying_signals_json,
                              ppi.problem_statement_json, ppi.score_total,
                              ppi.score_breakdown_json, ppi.priority_tier,
                              ppi.generation_mode AS intel_mode, ppi.model_used AS intel_model,
                              ppi.updated_at AS intel_updated_at
                       FROM prospect_accounts pa
                       LEFT JOIN product_prospect_intel ppi
                         ON ppi.prospect_id = pa.id AND ppi.product_id = ?
                       WHERE pa.id = ?""",
                    (product_id, prospect_id),
                )
            else:
                cur = await db.execute(
                    """SELECT pa.*,
                              (SELECT COUNT(*) FROM prospect_documents pd WHERE pd.prospect_id = pa.id) AS doc_count
                       FROM prospect_accounts pa WHERE pa.id = ?""",
                    (prospect_id,),
                )
            row = await cur.fetchone()
            if not row:
                return None
            result = self._fmt_prospect(row, include_intel=bool(product_id))
            doc_cur = await db.execute(
                "SELECT * FROM prospect_documents WHERE prospect_id = ? ORDER BY collected_at DESC",
                (prospect_id,),
            )
            doc_rows = await doc_cur.fetchall()
            result["documents"] = [self._fmt_doc(r) for r in doc_rows]
            return result

    async def upsert_prospect(
        self,
        *,
        company_name: str,
        domain: str = "",
        website: str = "",
        industry: str = "",
        company_size: str = "",
        location: str = "",
        contact_name: str = "",
        contact_title: str = "",
        contact_email: str = "",
        source: str = "local_import",
        notes: str = "",
        prospect_id: str | None = None,
    ) -> dict[str, Any]:
        pid = prospect_id or _new_id("prosp")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO prospect_accounts
                   (id, company_name, domain, website, industry, company_size, location,
                    contact_name, contact_title, contact_email, source, notes,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    company_name = excluded.company_name,
                    domain = excluded.domain,
                    website = excluded.website,
                    industry = excluded.industry,
                    company_size = excluded.company_size,
                    location = excluded.location,
                    contact_name = excluded.contact_name,
                    contact_title = excluded.contact_title,
                    contact_email = excluded.contact_email,
                    source = excluded.source,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at""",
                (
                    pid,
                    company_name.strip(),
                    domain.strip().lower(),
                    website.strip(),
                    industry.strip(),
                    company_size.strip(),
                    location.strip(),
                    contact_name.strip(),
                    contact_title.strip(),
                    contact_email.strip().lower(),
                    source.strip(),
                    notes.strip(),
                    now,
                    now,
                ),
            )
            await db.commit()
        return await self.get_prospect(pid)  # type: ignore[return-value]

    async def add_prospect_document(
        self,
        *,
        prospect_id: str,
        title: str,
        raw_text: str,
        source_url: str = "",
        collector_type: str = "local_stored",
        extracted_facts: list[str] | None = None,
        doc_id: str | None = None,
    ) -> dict[str, Any]:
        did = doc_id or _new_id("doc")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO prospect_documents
                   (id, prospect_id, title, source_url, collector_type, raw_text,
                    extracted_facts_json, collected_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    source_url = excluded.source_url,
                    collector_type = excluded.collector_type,
                    raw_text = excluded.raw_text,
                    extracted_facts_json = excluded.extracted_facts_json,
                    collected_at = excluded.collected_at""",
                (
                    did,
                    prospect_id,
                    title.strip(),
                    source_url.strip(),
                    collector_type,
                    raw_text,
                    json.dumps(extracted_facts or [], ensure_ascii=False),
                    now,
                ),
            )
            await db.commit()
        return {
            "id": did,
            "prospect_id": prospect_id,
            "title": title,
            "source_url": source_url,
            "collector_type": collector_type,
            "raw_text": raw_text,
            "extracted_facts": extracted_facts or [],
            "collected_at": now,
        }

    @staticmethod
    def _fmt_doc(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "prospect_id": d["prospect_id"],
            "title": d.get("title", ""),
            "source_url": d.get("source_url", ""),
            "collector_type": d.get("collector_type", "local_stored"),
            "raw_text": d.get("raw_text", ""),
            "extracted_facts": _loads(d.get("extracted_facts_json"), []),
            "collected_at": d.get("collected_at", ""),
        }

    @staticmethod
    def _fmt_prospect(row: aiosqlite.Row, *, include_intel: bool) -> dict[str, Any]:
        d = dict(row)
        out = {
            "id": d["id"],
            "company_name": d["company_name"],
            "domain": d.get("domain", ""),
            "website": d.get("website", ""),
            "industry": d.get("industry", ""),
            "company_size": d.get("company_size", ""),
            "location": d.get("location", ""),
            "contact_name": d.get("contact_name", ""),
            "contact_title": d.get("contact_title", ""),
            "contact_email": d.get("contact_email", ""),
            "source": d.get("source", ""),
            "notes": d.get("notes", ""),
            "doc_count": int(d.get("doc_count") or 0),
            "created_at": d.get("created_at", ""),
            "updated_at": d.get("updated_at", ""),
        }
        if include_intel:
            out["intelligence"] = {
                "research_brief": _loads(d.get("research_brief_json"), {}),
                "buying_signals": _loads(d.get("buying_signals_json"), []),
                "problem_statement": _loads(d.get("problem_statement_json"), {}),
                "score_total": int(d["score_total"]) if d.get("score_total") is not None else None,
                "score_breakdown": _loads(d.get("score_breakdown_json"), {}),
                "priority_tier": d.get("priority_tier") or "unscored",
                "generation_mode": d.get("intel_mode") or "",
                "model_used": d.get("intel_model") or "",
                "updated_at": d.get("intel_updated_at") or "",
            }
        return out

    # ── Per-Product Prospect Intelligence ────────────────────────────────

    async def save_prospect_intelligence(
        self,
        product_id: str,
        prospect_id: str,
        *,
        research_brief: dict[str, Any] | None = None,
        buying_signals: list[dict[str, Any]] | None = None,
        problem_statement: dict[str, Any] | None = None,
        score_total: int | None = None,
        score_breakdown: dict[str, Any] | None = None,
        priority_tier: str | None = None,
        generation_mode: str = "local_llm",
        model_used: str = "",
    ) -> dict[str, Any]:
        existing = await self.get_prospect(prospect_id, product_id=product_id)
        prev = (existing or {}).get("intelligence") or {}

        rb = research_brief if research_brief is not None else prev.get("research_brief", {})
        bs = buying_signals if buying_signals is not None else prev.get("buying_signals", [])
        ps = (
            problem_statement
            if problem_statement is not None
            else prev.get("problem_statement", {})
        )
        sc = score_total if score_total is not None else (prev.get("score_total") or 0)
        sb = score_breakdown if score_breakdown is not None else prev.get("score_breakdown", {})
        pt = priority_tier if priority_tier is not None else (prev.get("priority_tier") or "unscored")
        now = _utcnow()
        rec_id = _new_id("intel")

        async with self._connect() as db:
            await db.execute(
                """INSERT INTO product_prospect_intel
                   (id, product_id, prospect_id, research_brief_json, buying_signals_json,
                    problem_statement_json, score_total, score_breakdown_json, priority_tier,
                    generation_mode, model_used, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(product_id, prospect_id) DO UPDATE SET
                    research_brief_json = excluded.research_brief_json,
                    buying_signals_json = excluded.buying_signals_json,
                    problem_statement_json = excluded.problem_statement_json,
                    score_total = excluded.score_total,
                    score_breakdown_json = excluded.score_breakdown_json,
                    priority_tier = excluded.priority_tier,
                    generation_mode = excluded.generation_mode,
                    model_used = excluded.model_used,
                    updated_at = excluded.updated_at""",
                (
                    rec_id,
                    product_id,
                    prospect_id,
                    json.dumps(rb, ensure_ascii=False),
                    json.dumps(bs, ensure_ascii=False),
                    json.dumps(ps, ensure_ascii=False),
                    int(sc),
                    json.dumps(sb, ensure_ascii=False),
                    pt,
                    generation_mode,
                    model_used,
                    now,
                ),
            )
            await db.commit()
        return {
            "product_id": product_id,
            "prospect_id": prospect_id,
            "research_brief": rb,
            "buying_signals": bs,
            "problem_statement": ps,
            "score_total": int(sc),
            "score_breakdown": sb,
            "priority_tier": pt,
            "generation_mode": generation_mode,
            "model_used": model_used,
            "updated_at": now,
        }

    # ── Outreach Drafts ──────────────────────────────────────────────────

    async def save_outreach_draft(
        self,
        *,
        product_id: str,
        prospect_id: str,
        subject: str,
        body: str,
        evidence_citations: list[str],
        offer_used: str = "",
        model_used: str = "",
        generation_mode: str = "local_llm",
        status: str = "draft",
        draft_id: str | None = None,
    ) -> dict[str, Any]:
        did = draft_id or _new_id("draft")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO outreach_drafts
                   (id, product_id, prospect_id, subject, body, evidence_citations_json,
                    offer_used, status, is_simulated, model_used, generation_mode,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    subject = excluded.subject,
                    body = excluded.body,
                    evidence_citations_json = excluded.evidence_citations_json,
                    offer_used = excluded.offer_used,
                    status = excluded.status,
                    model_used = excluded.model_used,
                    generation_mode = excluded.generation_mode,
                    updated_at = excluded.updated_at""",
                (
                    did,
                    product_id,
                    prospect_id,
                    subject.strip(),
                    body.strip(),
                    json.dumps(evidence_citations, ensure_ascii=False),
                    offer_used.strip(),
                    status,
                    model_used,
                    generation_mode,
                    now,
                    now,
                ),
            )
            await db.commit()
        return await self.get_outreach_draft(did)  # type: ignore[return-value]

    async def get_outreach_draft(self, draft_id: str) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                """SELECT od.*, pa.company_name, pa.contact_name, pa.contact_title, pa.contact_email,
                          p.name AS product_name
                   FROM outreach_drafts od
                   LEFT JOIN prospect_accounts pa ON pa.id = od.prospect_id
                   LEFT JOIN products p ON p.id = od.product_id
                   WHERE od.id = ?""",
                (draft_id,),
            )
            row = await cur.fetchone()
            return self._fmt_draft(row) if row else None

    async def list_outreach_drafts(
        self, product_id: str | None = None, prospect_id: str | None = None
    ) -> list[dict[str, Any]]:
        clauses, params = [], []
        if product_id:
            clauses.append("od.product_id = ?")
            params.append(product_id)
        if prospect_id:
            clauses.append("od.prospect_id = ?")
            params.append(prospect_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                f"""SELECT od.*, pa.company_name, pa.contact_name, pa.contact_title, pa.contact_email,
                           p.name AS product_name
                    FROM outreach_drafts od
                    LEFT JOIN prospect_accounts pa ON pa.id = od.prospect_id
                    LEFT JOIN products p ON p.id = od.product_id
                    {where}
                    ORDER BY od.updated_at DESC""",
                params,
            )
            return [self._fmt_draft(r) for r in await cur.fetchall()]

    async def update_draft_status(self, draft_id: str, status: str) -> dict[str, Any] | None:
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                "UPDATE outreach_drafts SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, draft_id),
            )
            await db.commit()
        return await self.get_outreach_draft(draft_id)

    @staticmethod
    def _fmt_draft(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "product_id": d["product_id"],
            "product_name": d.get("product_name", ""),
            "prospect_id": d["prospect_id"],
            "company_name": d.get("company_name", ""),
            "contact_name": d.get("contact_name", ""),
            "contact_title": d.get("contact_title", ""),
            "contact_email": d.get("contact_email", ""),
            "subject": d.get("subject", ""),
            "body": d.get("body", ""),
            "evidence_citations": _loads(d.get("evidence_citations_json"), []),
            "offer_used": d.get("offer_used", ""),
            "status": d.get("status", "draft"),
            "is_simulated": bool(d.get("is_simulated", 1)),
            "model_used": d.get("model_used", ""),
            "generation_mode": d.get("generation_mode", "local_llm"),
            "created_at": d.get("created_at", ""),
            "updated_at": d.get("updated_at", ""),
        }

    # ── Sample Conversations & Reply Classification ──────────────────────

    async def upsert_conversation(
        self,
        *,
        product_id: str,
        prospect_id: str = "",
        prospect_name: str = "",
        prospect_company: str = "",
        subject: str = "",
        messages: list[dict[str, Any]],
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        cid = conversation_id or _new_id("conv")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO sample_conversations
                   (id, product_id, prospect_id, prospect_name, prospect_company, subject,
                    messages_json, is_simulated, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                   ON CONFLICT(id) DO UPDATE SET
                    product_id = excluded.product_id,
                    prospect_id = excluded.prospect_id,
                    prospect_name = excluded.prospect_name,
                    prospect_company = excluded.prospect_company,
                    subject = excluded.subject,
                    messages_json = excluded.messages_json""",
                (
                    cid,
                    product_id,
                    prospect_id,
                    prospect_name,
                    prospect_company,
                    subject,
                    json.dumps(messages, ensure_ascii=False),
                    now,
                ),
            )
            await db.commit()
        return await self.get_conversation(cid)  # type: ignore[return-value]

    async def save_conversation_classification(
        self,
        conversation_id: str,
        *,
        classified_intent: str,
        confidence: float,
        sentiment: str,
        recommended_stage: str,
        key_points: list[str],
        suggested_reply: str,
        model_used: str = "",
        generation_mode: str = "local_llm",
    ) -> dict[str, Any] | None:
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """UPDATE sample_conversations
                   SET classified_intent = ?, confidence = ?, sentiment = ?,
                       recommended_stage = ?, key_points_json = ?, suggested_reply = ?,
                       model_used = ?, generation_mode = ?, classified_at = ?
                   WHERE id = ?""",
                (
                    classified_intent,
                    float(confidence),
                    sentiment,
                    recommended_stage,
                    json.dumps(key_points, ensure_ascii=False),
                    suggested_reply,
                    model_used,
                    generation_mode,
                    now,
                    conversation_id,
                ),
            )
            await db.commit()
        return await self.get_conversation(conversation_id)

    async def get_conversation(self, conversation_id: str) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM sample_conversations WHERE id = ?", (conversation_id,)
            )
            row = await cur.fetchone()
            return self._fmt_conversation(row) if row else None

    async def list_conversations(self, product_id: str | None = None) -> list[dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            if product_id:
                cur = await db.execute(
                    "SELECT * FROM sample_conversations WHERE product_id = ? ORDER BY created_at DESC",
                    (product_id,),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM sample_conversations ORDER BY created_at DESC"
                )
            return [self._fmt_conversation(r) for r in await cur.fetchall()]

    @staticmethod
    def _fmt_conversation(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "product_id": d["product_id"],
            "prospect_id": d.get("prospect_id", ""),
            "prospect_name": d.get("prospect_name", ""),
            "prospect_company": d.get("prospect_company", ""),
            "subject": d.get("subject", ""),
            "messages": _loads(d.get("messages_json"), []),
            "classified_intent": d.get("classified_intent", ""),
            "confidence": float(d.get("confidence") or 0.0),
            "sentiment": d.get("sentiment", ""),
            "recommended_stage": d.get("recommended_stage", ""),
            "key_points": _loads(d.get("key_points_json"), []),
            "suggested_reply": d.get("suggested_reply", ""),
            "is_simulated": bool(d.get("is_simulated", 1)),
            "model_used": d.get("model_used", ""),
            "generation_mode": d.get("generation_mode", ""),
            "classified_at": d.get("classified_at") or "",
            "created_at": d.get("created_at", ""),
        }

    # ── AI Task Queue (Ollama Failure Handling) ──────────────────────────

    async def enqueue_task(
        self,
        *,
        workflow_type: str,
        product_id: str = "",
        prospect_id: str = "",
        conversation_id: str = "",
        payload: dict[str, Any] | None = None,
        error_message: str = "",
    ) -> dict[str, Any]:
        tid = _new_id("task")
        now = _utcnow()
        async with self._connect() as db:
            await db.execute(
                """INSERT INTO ai_task_queue
                   (id, workflow_type, product_id, prospect_id, conversation_id,
                    payload_json, status, error_message, attempts, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, 0, ?, ?)""",
                (
                    tid,
                    workflow_type,
                    product_id,
                    prospect_id,
                    conversation_id,
                    json.dumps(payload or {}, ensure_ascii=False),
                    error_message,
                    now,
                    now,
                ),
            )
            await db.commit()
        return await self.get_task(tid)  # type: ignore[return-value]

    async def get_task(self, task_id: str) -> dict[str, Any] | None:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM ai_task_queue WHERE id = ?", (task_id,))
            row = await cur.fetchone()
            return self._fmt_task(row) if row else None

    async def list_tasks(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            if status:
                cur = await db.execute(
                    "SELECT * FROM ai_task_queue WHERE status = ? ORDER BY created_at ASC LIMIT ?",
                    (status, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM ai_task_queue ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                )
            return [self._fmt_task(r) for r in await cur.fetchall()]

    async def update_task(
        self,
        task_id: str,
        *,
        status: str,
        error_message: str = "",
        result_summary: str = "",
        increment_attempts: bool = False,
    ) -> dict[str, Any] | None:
        now = _utcnow()
        completed = now if status == "completed" else None
        async with self._connect() as db:
            if increment_attempts:
                await db.execute(
                    """UPDATE ai_task_queue
                       SET status = ?, error_message = ?, result_summary = ?,
                           attempts = attempts + 1, updated_at = ?,
                           completed_at = COALESCE(?, completed_at)
                       WHERE id = ?""",
                    (status, error_message, result_summary, now, completed, task_id),
                )
            else:
                await db.execute(
                    """UPDATE ai_task_queue
                       SET status = ?, error_message = ?, result_summary = ?,
                           updated_at = ?, completed_at = COALESCE(?, completed_at)
                       WHERE id = ?""",
                    (status, error_message, result_summary, now, completed, task_id),
                )
            await db.commit()
        return await self.get_task(task_id)

    @staticmethod
    def _fmt_task(row: aiosqlite.Row) -> dict[str, Any]:
        d = dict(row)
        return {
            "id": d["id"],
            "workflow_type": d["workflow_type"],
            "product_id": d.get("product_id", ""),
            "prospect_id": d.get("prospect_id", ""),
            "conversation_id": d.get("conversation_id", ""),
            "payload": _loads(d.get("payload_json"), {}),
            "status": d.get("status", "queued"),
            "error_message": d.get("error_message", ""),
            "result_summary": d.get("result_summary", ""),
            "attempts": int(d.get("attempts") or 0),
            "created_at": d.get("created_at", ""),
            "updated_at": d.get("updated_at", ""),
            "completed_at": d.get("completed_at") or "",
        }

    # ── Inference Audit Logs (Zero-Cost Proof) ───────────────────────────

    async def log_inference(self, entry: dict[str, Any]) -> None:
        async with self._connect() as db:
            await db.execute(
                """INSERT OR REPLACE INTO inference_logs
                   (id, run_id, timestamp, workflow_type, node_name, product_id, prospect_id,
                    model, endpoint, prompt_tokens, completion_tokens, latency_ms,
                    cost_usd, is_local, status, error)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry.get("id") or _new_id("inf"),
                    entry.get("run_id", ""),
                    entry.get("timestamp") or _utcnow(),
                    entry.get("workflow_type", ""),
                    entry.get("node_name", ""),
                    entry.get("product_id", ""),
                    entry.get("prospect_id", ""),
                    entry.get("model", ""),
                    entry.get("endpoint", ""),
                    int(entry.get("prompt_tokens") or 0),
                    int(entry.get("completion_tokens") or 0),
                    int(entry.get("latency_ms") or 0),
                    0.0,  # Always $0.00 local inference
                    1 if entry.get("is_local", True) else 0,
                    entry.get("status", "ok"),
                    entry.get("error", ""),
                ),
            )
            await db.commit()

    async def list_inference_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM inference_logs ORDER BY timestamp DESC LIMIT ?", (limit,)
            )
            rows = await cur.fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_local"] = bool(d.get("is_local", 1))
                out.append(d)
            return out

    async def get_inference_summary(self) -> dict[str, Any]:
        async with self._connect() as db:
            cur = await db.execute(
                """SELECT COUNT(*) AS total_calls,
                          SUM(CASE WHEN status = 'ok' THEN 1 ELSE 0 END) AS ok_calls,
                          SUM(CASE WHEN is_local = 0 THEN 1 ELSE 0 END) AS external_calls,
                          COALESCE(SUM(prompt_tokens), 0) AS prompt_tokens,
                          COALESCE(SUM(completion_tokens), 0) AS completion_tokens,
                          COALESCE(AVG(CASE WHEN status = 'ok' THEN latency_ms END), 0) AS avg_latency_ms,
                          COALESCE(SUM(cost_usd), 0.0) AS total_cost_usd
                   FROM inference_logs"""
            )
            row = await cur.fetchone()
            return {
                "total_calls": int(row[0] or 0),
                "ok_calls": int(row[1] or 0),
                "external_llm_calls": int(row[2] or 0),
                "prompt_tokens": int(row[3] or 0),
                "completion_tokens": int(row[4] or 0),
                "avg_latency_ms": round(float(row[5] or 0.0), 1),
                "total_cost_usd": round(float(row[6] or 0.0), 4),
                "zero_cost_compliant": int(row[2] or 0) == 0 and float(row[6] or 0.0) == 0.0,
            }
