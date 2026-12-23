"""
Typed 6-node deterministic state graph (LangGraph topology) for KhaadyaSetu.
Nodes:
  1. guard_and_mask        -> input_guard + pii_masker
  2. fact_extractor        -> Hinglish slot extraction + strict Pydantic v2 validation
  3. policy_evaluator      -> pure-Python deterministic rule engine + pathway-flip diff
  4. rag_citation_lookup   -> official FSSAI/PIB inline clause citations
  5. slot_question_router  -> routes missing/flip/unresolved/ready states
  6. hinglish_explainer    -> concise Bulbul-ready Hinglish output
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from src.graph.state_machine import extract_facts_hinglish
from src.middleware.audit_logger import TelemetryAuditLogger
from src.middleware.input_guard import check_text_input, validate_llm_facts
from src.middleware.pii_masker import redact_pii
from src.ocr.shield import AntiReversionShield
from src.policy_engine.engine import PolicyEngine
from src.policy_engine.models import (
    BusinessFacts,
    EvaluationResult,
    PathwayDiff,
    PathwayTier,
    RequirementStatus,
)
from src.rag.retriever import OfficialCitationRetriever

RouteDecision = Literal["REFUSED", "ASK_SLOT", "PATHWAY_FLIPPED", "UNRESOLVED_ESCALATE", "READY_FOR_EXPORT"]


class KhaadyaSetuState(BaseModel):
    session_id: str = "demo-session"
    turn_id: int = 1
    raw_input: str = ""
    masked_input: str = ""
    guard_allowed: bool = True
    blocked_reason: Optional[str] = None
    refusal_hinglish: Optional[str] = None
    facts: BusinessFacts = Field(default_factory=BusinessFacts)
    previous_verdict: Optional[EvaluationResult] = None
    policy_verdict: Optional[EvaluationResult] = None
    pathway_flip_diff: Optional[PathwayDiff] = None
    ocr_documents: List[Dict[str, str]] = Field(default_factory=list)
    ocr_report: Optional[Dict[str, Any]] = None
    citations: List[Dict[str, str]] = Field(default_factory=list)
    route: RouteDecision = "ASK_SLOT"
    next_question_hinglish: Optional[str] = None
    reply_hinglish: str = ""
    latency_breakdown_ms: Dict[str, float] = Field(default_factory=dict)
    est_cost_inr: float = 0.0


class KhaadyaSetuGraph:
    """Executes the 6-node deterministic graph cleanly without letting LLMs decide eligibility."""

    def __init__(self, audit_log_path: str = "logs/audit.jsonl") -> None:
        self.engine = PolicyEngine()
        self.retriever = OfficialCitationRetriever()
        self.shield = AntiReversionShield()
        self.telemetry = TelemetryAuditLogger(audit_log_path)

    # Node 1: guard_and_mask
    def guard_and_mask(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        guard = check_text_input(state.raw_input)
        state.guard_allowed = guard.allowed
        if not guard.allowed:
            state.blocked_reason = guard.blocked_reason
            state.refusal_hinglish = guard.refusal_hinglish
            state.masked_input = redact_pii(state.raw_input[:200], redact_address=True)
            state.route = "REFUSED"
            state.reply_hinglish = guard.refusal_hinglish or "Request refuse kar di gayi hai."
            return state
        state.masked_input = redact_pii(guard.sanitized_text, redact_address=False)
        return state

    # Node 2: fact_extractor (LLM slot extraction role ONLY)
    def fact_extractor(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        t0 = time.perf_counter()
        raw_new, _ = extract_facts_hinglish(state.masked_input, state.facts)
        strict, err = validate_llm_facts(raw_new.model_dump())
        if err or strict is None:
            state.guard_allowed = False
            state.blocked_reason = "INVALID_EXTRACTED_SCHEMA"
            state.route = "REFUSED"
            state.reply_hinglish = "Extracted business facts invalid hain. Kripya dobara batayein."
        else:
            state.facts = BusinessFacts(**strict.model_dump())
        state.latency_breakdown_ms["llm_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return state

    # Node 3: policy_evaluator (pure-Python deterministic authority)
    def policy_evaluator(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        t0 = time.perf_counter()
        ocr_blockers: List[str] = []
        if state.ocr_documents:
            state.ocr_report = self.shield.check_documents(state.ocr_documents)
            ocr_blockers = state.ocr_report["blocker_messages"]
        verdict = self.engine.evaluate(state.facts, ocr_blockers=ocr_blockers)
        state.policy_verdict = verdict
        if state.previous_verdict is not None:
            diff = self.engine.diff_evaluations(
                state.facts, state.facts, state.previous_verdict, verdict
            )
            if diff.pathway_changed:
                state.pathway_flip_diff = diff
        state.latency_breakdown_ms["policy_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return state

    # Node 4: rag_citation_lookup (official FSSAI/PIB citations only)
    def rag_citation_lookup(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        pathway_str = state.policy_verdict.pathway.value if state.policy_verdict else ""
        state.citations = self.retriever.search(f"{pathway_str} {state.masked_input}", top_k=2)
        return state

    # Node 5: slot_question_router
    def slot_question_router(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        ev = state.policy_verdict
        if ev is None:
            state.route = "REFUSED"
            return state
        if ev.pathway == PathwayTier.UNRESOLVED or ev.escalation_required:
            state.route = "UNRESOLVED_ESCALATE"
            return state
        if state.pathway_flip_diff and state.pathway_flip_diff.pathway_changed:
            state.route = "PATHWAY_FLIPPED"
            return state
        if ev.missing_facts:
            slot = ev.missing_facts[0]
            prompts = {
                "kob": "Aapka business kis type ka hai — manufacturing, retail, wholesale ya cloud kitchen?",
                "annual_turnover_inr": "Aapka saal ka approximate turnover kitna hai (lakh ya crore mein)?",
                "state": "Aapka business kis state mein operate karta hai?",
                "uses_water_as_ingredient": "Kya product banane mein paani ek ingredient ke roop mein use hota hai?",
            }
            state.next_question_hinglish = prompts.get(slot, f"Kripya '{slot}' confirm karein.")
            state.route = "ASK_SLOT"
            return state
        state.route = "READY_FOR_EXPORT"
        return state

    # Node 6: hinglish_explainer
    def hinglish_explainer(self, state: KhaadyaSetuState) -> KhaadyaSetuState:
        ev = state.policy_verdict
        if ev is None:
            return state
        parts: List[str] = []
        if state.route == "UNRESOLVED_ESCALATE":
            parts.append(
                "Is product ya documents mein ambiguity/mismatch mila hai, isliye main license guess nahi karunga. "
                "Isse UNRESOLVED mark karke Officer Escalation Memo taiyaar hai."
            )
        elif state.route == "PATHWAY_FLIPPED" and state.pathway_flip_diff:
            d = state.pathway_flip_diff
            parts.append(
                f"Pathway flip alert! {d.previous_pathway.value} se {d.new_pathway.value} ho gaya ({d.summary})."
            )
        else:
            parts.append(
                f"April 2026 FSSAI rules ke hisaab se aapka pathway {ev.pathway.value} "
                f"({ev.form}, {ev.fee_range_inr}, perpetual validity) hai."
            )
        if ev.tatkal.requested and ev.tatkal.status == RequirementStatus.INAPPLICABLE:
            parts.append("Manufacturing units ke liye Tatkal INAPPLICABLE hai — standard Form B lagana hoga.")
        if state.next_question_hinglish:
            parts.append(state.next_question_hinglish)
        if state.citations:
            parts.append(f"Source: {state.citations[0]['source']}.")
        state.reply_hinglish = " ".join(parts)
        return state

    def run(
        self,
        state: KhaadyaSetuState,
        stt_ms: float = 0.0,
        tts_ttfb_ms: float = 0.0,
        extra_cost_inr: float = 0.0,
    ) -> KhaadyaSetuState:
        state.latency_breakdown_ms = {"stt_ms": stt_ms, "llm_ms": 0.0, "policy_ms": 0.0, "tts_ttfb_ms": tts_ttfb_ms}

        state = self.guard_and_mask(state)
        if state.guard_allowed:
            state = self.fact_extractor(state)
        if state.guard_allowed:
            state = self.policy_evaluator(state)
            state = self.rag_citation_lookup(state)
            state = self.slot_question_router(state)
            state = self.hinglish_explainer(state)

        # Simulated LLM + OCR unit cost share (~₹0.15/turn) + caller audio cost
        state.est_cost_inr = round(extra_cost_inr + (0.15 if state.guard_allowed else 0.0), 4)

        self.telemetry.log_turn(
            session_id=state.session_id,
            turn_id=state.turn_id,
            extracted_facts=state.facts.model_dump(),
            policy_verdict=state.policy_verdict.model_dump() if state.policy_verdict else None,
            pathway_flip_diff=state.pathway_flip_diff.model_dump() if state.pathway_flip_diff else None,
            citations=state.citations,
            latency_breakdown_ms=state.latency_breakdown_ms,
            est_cost_inr=state.est_cost_inr,
            blocked_reason=state.blocked_reason,
        )
        return state
