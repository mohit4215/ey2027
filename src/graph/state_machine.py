"""Deterministic conversation state machine (LangGraph-compatible) & Hinglish slot extractor."""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional, Tuple

from src.middleware.input_guard import check_text_input, validate_llm_facts
from src.middleware.pii_audit import AuditLogger, mask_pii_text
from src.ocr.shield import AntiReversionShield
from src.policy_engine.engine import PolicyEngine
from src.policy_engine.models import BusinessFacts, EvaluationResult, PathwayDiff, PathwayTier, RequirementStatus
from src.rag.retriever import OfficialCitationRetriever


def extract_facts_hinglish(text: str, existing: BusinessFacts) -> Tuple[BusinessFacts, Dict[str, Any]]:
    """
    Lightweight deterministic Hinglish slot extractor (drop-in fallback when LLM_API_KEY is unset).
    In production, an LLM fills the same BusinessFacts schema — it NEVER decides eligibility.
    """
    lower = text.lower()
    data = existing.model_dump()
    updated: Dict[str, Any] = {}

    # Turnover extraction (e.g., "40 lakh", "1.6 crore", "2 cr", "50l")
    cr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:crore|cr)\b", lower)
    lk_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lk|l)\b", lower)
    if cr_match:
        val = int(float(cr_match.group(1)) * 10_000_000)
        data["annual_turnover_inr"] = val
        updated["annual_turnover_inr"] = val
    elif lk_match:
        val = int(float(lk_match.group(1)) * 100_000)
        data["annual_turnover_inr"] = val
        updated["annual_turnover_inr"] = val

    # Kind of Business (KoB)
    kob_map = [
        (["achaar", "pickle", "manufactur", "factory", "unit", "spice", "masala", "bakery", "bana"], "MANUFACTURER"),
        (["repack", "label"], "REPACKER"),
        (["cloud kitchen", "home kitchen", "tiffin"], "CLOUD_KITCHEN"),
        (["restaurant", "cafe", "hotel", "dhaba"], "RESTAURANT"),
        (["cater"], "CATERER"),
        (["wholesal", "thok"], "WHOLESALER"),
        (["distribut"], "DISTRIBUTOR"),
        (["transport", "truck", "cold chain"], "TRANSPORTER"),
        (["storage", "warehouse", "godown"], "STORAGE"),
        (["retail", "kirana", "dukaan", "shop"], "RETAILER"),
    ]
    if not data.get("kob"):
        for kws, kob in kob_map:
            if any(k in lower for k in kws):
                data["kob"] = kob
                updated["kob"] = kob
                break

    # State detection (common Indian states / cities)
    city_state = {
        "jaipur": ("Jaipur", "Rajasthan"),
        "rajasthan": (None, "Rajasthan"),
        "delhi": ("New Delhi", "Delhi"),
        "mumbai": ("Mumbai", "Maharashtra"),
        "pune": ("Pune", "Maharashtra"),
        "maharashtra": (None, "Maharashtra"),
        "bengaluru": ("Bengaluru", "Karnataka"),
        "bangalore": ("Bengaluru", "Karnataka"),
        "chennai": ("Chennai", "Tamil Nadu"),
        "hyderabad": ("Hyderabad", "Telangana"),
        "lucknow": ("Lucknow", "Uttar Pradesh"),
        "indore": ("Indore", "Madhya Pradesh"),
    }
    for key, (city, state) in city_state.items():
        if key in lower:
            if city and not data.get("city"):
                data["city"] = city
                updated["city"] = city
            if not data.get("state"):
                data["state"] = state
                updated["state"] = state
            break

    # E-commerce triggers
    if any(k in lower for k in ["amazon", "flipkart", "swiggy", "zomato", "meesho", "online", "e-comm", "ecommerce"]):
        data["is_ecommerce"] = True
        updated["is_ecommerce"] = True

    # Import / export / multi-state
    if any(k in lower for k in ["import", "videsh se mang"]):
        data["is_importer"] = True
        updated["is_importer"] = True
    if any(k in lower for k in ["export", "bidesh bhej", "videsh bhej"]):
        data["is_exporter"] = True
        updated["is_exporter"] = True
    if any(k in lower for k in ["multi-state", "do rajya", "multiple states", "dusre state"]):
        data["is_multi_state"] = True
        updated["is_multi_state"] = True

    # Water as ingredient
    if any(k in lower for k in ["paani use", "water use", "paani ingredient", "paani lagta", "yes water"]):
        data["uses_water_as_ingredient"] = True
        updated["uses_water_as_ingredient"] = True
    elif any(k in lower for k in ["no water", "paani nahi"]):
        data["uses_water_as_ingredient"] = False
        updated["uses_water_as_ingredient"] = False

    # Tatkal request
    if "tatkal" in lower:
        data["requested_tatkal"] = True
        updated["requested_tatkal"] = True

    # Capture product description if hybrid keywords or food descriptors appear
    hybrid_kws = ["herbal", "immunity", "ayurvedic", "nutraceutical", "supplement", "medicinal", "fermented", "achaar"]
    if any(k in lower for k in hybrid_kws):
        prev_desc = data.get("product_description") or ""
        data["product_description"] = (prev_desc + " " + mask_pii_text(text)).strip()
        updated["product_description"] = data["product_description"]

    return BusinessFacts(**data), updated


class KhaadyaSetuOrchestrator:
    """
    Runs the full turn-by-turn neuro-symbolic loop:
      PII Mask -> Out-of-Scope Guard -> Slot Extract -> Policy Engine -> Pathway Diff -> Hinglish Explain -> Audit Log
    """

    def __init__(self, audit_log_path: str = "logs/audit.jsonl") -> None:
        self.engine = PolicyEngine()
        self.retriever = OfficialCitationRetriever()
        self.shield = AntiReversionShield()
        self.audit = AuditLogger(audit_log_path)

    def _explain_hinglish(
        self,
        eval_res: EvaluationResult,
        diff: Optional[PathwayDiff],
        ocr_warnings: List[str],
    ) -> str:
        if eval_res.pathway == PathwayTier.UNRESOLVED:
            return (
                "Maaf kijiye, is product mein hybrid/proprietary overlap lag raha hai — main KoB code guess nahi kar sakta. "
                "Isse UNRESOLVED mark karke official FSSAI clarification memo taiyaar kar diya hai."
            )
        lines: List[str] = []
        if diff and diff.pathway_changed:
            lines.append(
                f"Dhyan dijiye! Nayi jaankari ke baad aapka pathway badal gaya hai: "
                f"{diff.previous_pathway.value} se {diff.new_pathway.value} ({diff.summary})."
            )
        else:
            lines.append(
                f"April 2026 FSSAI rules ke hisaab se aapke liye {eval_res.pathway.value} ({eval_res.form}, "
                f"{eval_res.fee_range_inr}) apply hota hai."
            )
        if eval_res.tatkal.requested and eval_res.tatkal.status == RequirementStatus.INAPPLICABLE:
            lines.append("Tatkal sirf low-risk retail/wholesale/transport ke liye hai; manufacturing standard Form B mein jayega.")
        if eval_res.missing_facts:
            lines.append(f"Aage badhne ke liye mujhe yeh facts chahiye: {', '.join(eval_res.missing_facts)}.")
        if eval_res.missing_documents:
            lines.append(f"Abhi {len(eval_res.missing_documents)} document(s) pending hain (e.g., {eval_res.missing_documents[0]}).")
        if ocr_warnings:
            lines.append(
                "Warning: Documents mein naam/address mismatch mila hai — 30-day FoSCoS auto-rejection se bachne ke liye pehle fix karein."
            )
        lines.append("Note: Yeh sirf advisory readiness pack hai — KhaadyaSetu live FoSCoS submit nahi karta.")
        return " ".join(lines)

    def handle_turn(
        self,
        session_id: str,
        user_text: str,
        current_facts: Optional[BusinessFacts] = None,
        documents: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        guard = check_text_input(user_text)
        masked_text = mask_pii_text(guard.sanitized_text if guard.allowed else user_text[:200])
        facts = current_facts or BusinessFacts()

        # Hard guardrail: block prompt injection, oversized payloads & out-of-scope queries
        if not guard.allowed:
            self.audit.log(
                session_id,
                f"guard_blocked:{guard.blocked_reason}",
                {"text": masked_text, "flags": guard.flags},
            )
            return {
                "session_id": session_id,
                "refused": True,
                "blocked_reason": guard.blocked_reason,
                "reply_hinglish": guard.refusal_hinglish,
                "facts": facts.model_dump(),
                "evaluation": None,
                "diff": None,
                "ocr_report": None,
                "citations": [],
                "policy_latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        old_eval = self.engine.evaluate(facts) if (facts.kob or facts.annual_turnover_inr is not None) else None
        raw_new_facts, updated_fields = extract_facts_hinglish(masked_text, facts)
        strict_facts, schema_err = validate_llm_facts(raw_new_facts.model_dump())
        if schema_err or strict_facts is None:
            self.audit.log(session_id, "schema_validation_failed", {"error": schema_err})
            return {
                "session_id": session_id,
                "refused": True,
                "blocked_reason": "INVALID_EXTRACTED_SCHEMA",
                "reply_hinglish": "Extracted business facts invalid hain. Kripya apni details saaf-saaf dobara batayein.",
                "facts": facts.model_dump(),
                "evaluation": None,
                "diff": None,
                "ocr_report": None,
                "citations": [],
                "policy_latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }
        new_facts = BusinessFacts(**strict_facts.model_dump())

        ocr_report = self.shield.check_documents(documents or []) if documents else None
        ocr_blockers = ocr_report["blocker_messages"] if ocr_report else []

        t_pol = time.perf_counter()
        new_eval = self.engine.evaluate(new_facts, ocr_blockers=ocr_blockers)
        policy_ms = round((time.perf_counter() - t_pol) * 1000, 2)

        diff = (
            self.engine.diff_evaluations(facts, new_facts, old_eval, new_eval)
            if old_eval is not None and (old_eval.pathway != new_eval.pathway or updated_fields)
            else None
        )
        citations = self.retriever.search(f"{new_eval.pathway.value} {masked_text}", top_k=2)
        reply = self._explain_hinglish(new_eval, diff, ocr_blockers)

        self.audit.log(
            session_id,
            "turn_evaluated",
            {
                "masked_input": masked_text,
                "updated_fields": updated_fields,
                "pathway": new_eval.pathway.value,
                "confidence": new_eval.confidence,
                "escalation_required": new_eval.escalation_required,
                "diff_summary": diff.summary if diff else None,
            },
        )

        return {
            "session_id": session_id,
            "refused": False,
            "reply_hinglish": reply,
            "facts": new_facts.model_dump(),
            "updated_fields": updated_fields,
            "evaluation": new_eval.model_dump(),
            "diff": diff.model_dump() if diff else None,
            "ocr_report": ocr_report,
            "citations": citations,
            "policy_latency_ms": policy_ms,
        }
