"""Exporter 4: Officer Escalation Memo (JSON + PDF) for UNRESOLVED / HIGH-mismatch cases."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.exporters.pdf_renderer import render_html_to_pdf_bytes
from src.middleware.pii_masker import redact_obj
from src.ocr.mismatch_shield import MismatchReport
from src.policy_engine.models import BusinessFacts, EvaluationResult


def build_escalation_memo_json(
    session_id: str,
    facts: BusinessFacts,
    evaluation: EvaluationResult,
    mismatch_report: Optional[MismatchReport] = None,
) -> Dict[str, Any]:
    reasons: List[str] = list(evaluation.escalation_reasons)
    mismatch_evidence: List[Dict[str, Any]] = []
    if mismatch_report:
        reasons.extend(mismatch_report.blocker_messages)
        mismatch_evidence = [m.model_dump() for m in mismatch_report.mismatches]

    questions = [
        "Please confirm the correct FoSCoS Kind of Business (KoB) and product category code for this product description.",
    ]
    if mismatch_evidence:
        questions.append(
            "Please advise which supporting rectification document is acceptable to resolve the cross-document identity/address mismatch."
        )

    return redact_obj({
        "artifact": "escalation_memo",
        "watermark": "ADVISORY & DRAFT ONLY — OFFICER CLARIFICATION REQUEST",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "recipient": "Designated Food Safety Officer / Regional FSSAI Licensing Office",
        "pathway_status": evaluation.pathway.value,
        "confidence": evaluation.confidence,
        "entity_summary": facts.model_dump(),
        "ambiguity_and_blocker_reasons": reasons,
        "mismatch_evidence": mismatch_evidence,
        "clarification_questions": questions,
        "advisory_disclaimer": evaluation.advisory_disclaimer,
    })


def export_escalation_memo_pdf(memo: Dict[str, Any]) -> bytes:
    r_li = "".join(f"<li>{r}</li>" for r in memo.get("ambiguity_and_blocker_reasons", []))
    q_li = "".join(f"<li>{q}</li>" for q in memo.get("clarification_questions", []))
    html = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Officer Escalation Memo</title>
<style>body{{font-family:'Segoe UI',Arial,sans-serif;margin:24px;color:#1E293B;}}
.hdr{{background:#161622;color:#fff;padding:16px;border-top:5px solid #E11D48;border-radius:6px;}}</style>
</head><body><div class='hdr'><h1>FSSAI Officer Escalation Memo</h1>
<p>{memo['watermark']} · Session: {memo['session_id']}</p></div>
<p><strong>To:</strong> {memo['recipient']}</p>
<p><strong>Pathway Status:</strong> {memo['pathway_status']} | <strong>Confidence:</strong> {memo['confidence']}</p>
<h3>Ambiguity &amp; Cross-Document Blocker Reasons</h3><ul>{r_li or '<li>None</li>'}</ul>
<h3>Questions for Official Clarification</h3><ul>{q_li}</ul>
<p style='margin-top:16px;font-size:10px;color:#64748B;'>{memo['advisory_disclaimer']}</p></body></html>"""
    return render_html_to_pdf_bytes(html, title="KhaadyaSetu Officer Escalation Memo")
