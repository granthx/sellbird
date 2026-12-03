"""Deterministic non-LLM sales intelligence & fallback logic.

Used in two ways:
1. As the transparent rule + local-embedding core of Hybrid Prospect Scoring.
2. As safe, explicitly-labeled deterministic functionality when Ollama is
   unavailable (Assignment Section 6 — zero cloud fallback).
"""

from __future__ import annotations

import re
from typing import Any

from sellbird.local_ai.embeddings import LocalEmbeddingEngine, get_embedding_engine


def _combine_prospect_text(prospect: dict[str, Any], documents: list[dict[str, Any]]) -> str:
    parts = [
        prospect.get("company_name", ""),
        prospect.get("industry", ""),
        prospect.get("company_size", ""),
        prospect.get("location", ""),
        prospect.get("contact_title", ""),
        prospect.get("notes", ""),
    ]
    for doc in documents:
        parts.append(doc.get("title", ""))
        parts.append(doc.get("raw_text", ""))
        parts.extend(doc.get("extracted_facts", []))
    return "\n".join(p for p in parts if p).strip()


def _icp_to_text(product: dict[str, Any]) -> str:
    icp = product.get("icp") or {}
    parts = [
        product.get("name", ""),
        product.get("tagline", ""),
        product.get("description", ""),
        " ".join(product.get("key_benefits") or []),
        icp.get("icp_summary", ""),
        " ".join(icp.get("target_industries") or []),
        " ".join(icp.get("decision_maker_titles") or []),
        " ".join(icp.get("pain_points") or []),
        " ".join(icp.get("buying_triggers") or []),
    ]
    return "\n".join(p for p in parts if p).strip()


def _token_overlap(needle: str, haystack: str) -> bool:
    n_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", (needle or "").lower())}
    h_lower = (haystack or "").lower()
    if not n_tokens:
        return False
    if (needle or "").lower().strip() in h_lower:
        return True
    matched = sum(1 for t in n_tokens if t in h_lower)
    return matched >= max(1, (len(n_tokens) + 1) // 2)


def classify_signals_deterministic(
    product: dict[str, Any],
    prospect: dict[str, Any],
    documents: list[dict[str, Any]],
    embedding_engine: LocalEmbeddingEngine | None = None,
) -> list[dict[str, Any]]:
    """Detect buying signals deterministically using rules + local embeddings."""
    engine = embedding_engine or get_embedding_engine()
    icp = product.get("icp") or {}
    triggers = icp.get("buying_triggers") or []
    pain_points = icp.get("pain_points") or []
    full_text = _combine_prospect_text(prospect, documents)
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?\n])\s+", full_text)
        if len(s.strip()) >= 20
    ][:60]

    signals: list[dict[str, Any]] = []
    seen_labels: set[str] = set()

    # Check standard high-value B2B trigger patterns grounded in stored text
    keyword_rules = [
        (
            "hiring_expansion",
            "Active technical / operational hiring",
            r"\b(hiring|open roles?|careers|recruiting|engineers?|devops|security|compliance)\b",
        ),
        (
            "compliance_pressure",
            "Compliance or security audit readiness",
            r"\b(soc\s*2|iso\s*27001|hipaa|gdpr|audit|compliance|security review|zero trust)\b",
        ),
        (
            "growth_funding",
            "Recent funding or rapid scaling",
            r"\b(series\s+[a-d]|raised\s+\$|funding|expansion|new markets?|scaling|doubled)\b",
        ),
        (
            "tech_modernization",
            "Infrastructure / workflow modernization",
            r"\b(migrating|kubernetes|terraform|ci/cd|manual|bottleneck|downtime|legacy|automate)\b",
        ),
    ]

    for category, label, pattern in keyword_rules:
        for sent in sentences:
            if re.search(pattern, sent, re.IGNORECASE):
                sim = engine.text_similarity(sent, _icp_to_text(product)) if _icp_to_text(product) else 0.5
                if sim >= 0.22 and label not in seen_labels:
                    seen_labels.add(label)
                    strength = "high" if sim >= 0.42 else "medium"
                    signals.append(
                        {
                            "category": category,
                            "label": label,
                            "strength": strength,
                            "confidence": round(min(0.85, max(0.45, sim + 0.25)), 2),
                            "evidence": sent[:240],
                            "relevance": f"Matched local text against {product.get('name', 'product')} context (deterministic fallback).",
                        }
                    )
                break

    # Match product-specific ICP buying triggers via local Sentence-Transformers
    for trigger in (triggers + pain_points)[:8]:
        best_sent = ""
        best_sim = 0.0
        for sent in sentences:
            sim = engine.text_similarity(trigger, sent)
            if sim > best_sim:
                best_sim = sim
                best_sent = sent
        if best_sim >= 0.38 and trigger not in seen_labels:
            seen_labels.add(trigger)
            signals.append(
                {
                    "category": "icp_trigger_match",
                    "label": trigger[:90],
                    "strength": "high" if best_sim >= 0.52 else "medium",
                    "confidence": round(best_sim, 2),
                    "evidence": best_sent[:240],
                    "relevance": f"Local embedding similarity {best_sim:.2f} with ICP trigger for {product.get('name', 'product')}.",
                }
            )

    return signals[:6]


def score_prospect_deterministic(
    product: dict[str, Any],
    prospect: dict[str, Any],
    documents: list[dict[str, Any]],
    buying_signals: list[dict[str, Any]] | None = None,
    llm_qualification_pts: int = 0,
    llm_rationale: str = "",
    icp_embedding: list[float] | None = None,
    embedding_engine: LocalEmbeddingEngine | None = None,
) -> dict[str, Any]:
    """Compute explainable 0-100 hybrid prospect score for a specific product.

    Components:
    - Rule-based ICP match (0-30): industry, company size, decision-maker title, email reachability.
    - Local Sentence-Transformers semantic fit (0-30): cosine similarity between ICP & prospect docs.
    - Buying-signal strength (0-25): weighted sum of verified product-relevant signals.
    - Local LLM qualification bonus (0-15): added when local LLM ran (0 in deterministic-only mode).
    """
    engine = embedding_engine or get_embedding_engine()
    icp = product.get("icp") or {}
    reasons: list[str] = []

    # 1. Rule-based ICP fit (max 30)
    rule_score = 0
    industries = icp.get("target_industries") or []
    prospect_ind = (prospect.get("industry") or "").strip()
    if prospect_ind and any(_token_overlap(ind, prospect_ind) for ind in industries):
        rule_score += 10
        reasons.append(f"Industry match: {prospect_ind} (+10)")
    elif prospect_ind:
        rule_score += 3
        reasons.append(f"Adjacent industry: {prospect_ind} (+3)")

    titles = icp.get("decision_maker_titles") or []
    contact_title = (prospect.get("contact_title") or "").strip()
    if contact_title and any(_token_overlap(t, contact_title) for t in titles):
        rule_score += 10
        reasons.append(f"Decision-maker title match: {contact_title} (+10)")
    elif contact_title:
        rule_score += 4
        reasons.append(f"Named stakeholder: {contact_title} (+4)")

    sizes = icp.get("company_sizes") or []
    psize = (prospect.get("company_size") or "").strip()
    if psize and (not sizes or any(_token_overlap(sz, psize) for sz in sizes)):
        rule_score += 5
        reasons.append(f"Company size fit: {psize} (+5)")

    if prospect.get("contact_email"):
        rule_score += 5
        reasons.append("Direct contact email present (+5)")

    rule_score = min(30, rule_score)

    # Disqualifier check
    disqualifiers = icp.get("disqualifiers") or []
    prospect_blob = _combine_prospect_text(prospect, documents)
    disqualified_hits = [
        dq for dq in disqualifiers if dq and _token_overlap(dq, prospect_blob)
    ]

    # 2. Local Sentence-Transformers semantic similarity (max 30)
    icp_text = _icp_to_text(product)
    if icp_embedding:
        prosp_vec = engine.embed_text(prospect_blob[:4000])
        raw_sim = max(0.0, engine.cosine_similarity(icp_embedding, prosp_vec))
    else:
        raw_sim = engine.text_similarity(icp_text[:4000], prospect_blob[:4000]) if icp_text else 0.0

    # Map typical cosine similarity range [0.15, 0.72] smoothly into [0, 30]
    normalized_sim = max(0.0, min(1.0, (raw_sim - 0.12) / 0.58))
    semantic_score = int(round(normalized_sim * 30))
    reasons.append(
        f"Local semantic ICP similarity: {raw_sim:.2f} (+{semantic_score}/30 via {engine.backend_info['active_backend']})"
    )

    # 3. Buying-signal strength (max 25)
    sigs = buying_signals if buying_signals is not None else []
    sig_pts = 0
    for s in sigs:
        st = str(s.get("strength", "medium")).lower()
        sig_pts += 9 if st == "high" else 5 if st == "medium" else 2
    signal_score = min(25, sig_pts)
    if sigs:
        reasons.append(f"{len(sigs)} buying signal(s) detected (+{signal_score}/25)")

    # 4. Local LLM qualification fit (max 15)
    llm_pts = max(0, min(15, int(llm_qualification_pts)))
    if llm_pts > 0:
        reasons.append(f"Local Qwen3 qualification score (+{llm_pts}/15)")
        if llm_rationale:
            reasons.append(f"LLM rationale: {llm_rationale}")

    penalty = min(20, 10 * len(disqualified_hits))
    if penalty:
        reasons.append(f"Disqualifier overlap ({', '.join(disqualified_hits[:2])}): -{penalty}")

    total = max(0, min(100, rule_score + semantic_score + signal_score + llm_pts - penalty))
    tier = "hot" if total >= 70 else "warm" if total >= 45 else "cold"

    return {
        "score_total": total,
        "priority_tier": tier,
        "score_breakdown": {
            "rule_icp_score": rule_score,
            "semantic_similarity_score": semantic_score,
            "semantic_cosine_raw": round(raw_sim, 4),
            "buying_signal_score": signal_score,
            "llm_qualification_score": llm_pts,
            "disqualifier_penalty": penalty,
            "reasons": reasons,
            "embedding_backend": engine.backend_info["active_backend"],
        },
    }


def classify_reply_deterministic(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Rule-based fallback reply classifier when local Ollama is offline."""
    prospect_msgs = [
        m.get("content", "")
        for m in messages
        if str(m.get("sender", "")).lower() == "prospect"
    ]
    latest = (prospect_msgs[-1] if prospect_msgs else (messages[-1].get("content", "") if messages else "")).strip()
    low = latest.lower()

    if any(k in low for k in ("out of office", "ooo", "vacation", "back on", "auto-reply", "away from")):
        intent, sentiment, stage = "out_of_office", "neutral", "initial_outreach"
        reply = "Thanks for the heads-up — I will follow up once you are back."
    elif any(k in low for k in ("unsubscribe", "remove me", "not interested", "stop emailing", "no thanks", "pass on this")):
        intent, sentiment, stage = "not_interested", "negative", "closed_lost"
        reply = "Understood — I have removed you from follow-ups. Wishing you the best."
    elif any(k in low for k in ("wrong person", "reach out to", "cc'ing", "talk to my", "not my area", "handles this")):
        intent, sentiment, stage = "wrong_person", "neutral", "qualifying"
        reply = "Appreciate the pointer! I will reach out to the colleague you mentioned."
    elif any(k in low for k in ("pricing", "cost", "how much", "budget", "quote", "plans")):
        intent, sentiment, stage = "pricing_question", "positive", "qualifying"
        reply = "Happy to share a clear breakdown of pricing tiers and estimate fit for your team size."
    elif any(k in low for k in ("next quarter", "q3", "q4", "later this year", "not right now", "check back", "busy right now")):
        intent, sentiment, stage = "timing_later", "neutral", "qualifying"
        reply = "Makes complete sense — I will circle back next quarter with a quick update."
    elif any(k in low for k in ("already use", "competitor", "concern", "security", "on-prem", "too complex", "migrating")):
        intent, sentiment, stage = "objection", "mixed", "negotiating"
        reply = "Great point — happy to address how we integrate alongside your current setup with minimal lift."
    elif any(k in low for k in ("interested", "let's talk", "sounds good", "send over", "book", "tuesday", "thursday", "call", "demo", "yes")):
        intent, sentiment, stage = "interested", "positive", "engaged"
        reply = "Great to hear! Let me share a couple of times and the free assessment we discussed."
    else:
        intent, sentiment, stage = "objection", "neutral", "qualifying"
        reply = "Thanks for replying — happy to clarify any details helpful for your team."

    return {
        "classified_intent": intent,
        "confidence": 0.65,
        "sentiment": sentiment,
        "recommended_stage": stage,
        "key_points": [f"Deterministic keyword classification on latest prospect message ({len(latest)} chars)."],
        "suggested_reply": reply,
        "generation_mode": "deterministic_fallback",
        "model_used": "deterministic_rules",
    }
