"""Exporter 2: Draft Mock Form A / Form B with hard blocker gate."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.exporters.pdf_renderer import render_html_to_pdf_bytes
from src.middleware.pii_masker import redact_obj
from src.ocr.mismatch_shield import MismatchReport
from src.policy_engine.models import BusinessFacts, EvaluationResult


def build_mock_form_json(
    session_id: str,
    facts: BusinessFacts,
    evaluation: EvaluationResult,
    mismatch_report: Optional[MismatchReport] = None,
) -> Dict[str, Any]:
    """Hard gate: refuse to finalize Mock Form A/B if PENDING docs or HIGH mismatches exist."""
    blockers: List[str] = []
    if evaluation.missing_documents:
        blockers.extend([f"PENDING document: {d}" for d in evaluation.missing_documents])
    if mismatch_report:
        if mismatch_report.missing_proofs:
            blockers.extend([f"PENDING proof: {p.name}" for p in mismatch_report.missing_proofs])
        if mismatch_report.reversion_risk_level in ("HIGH", "CRITICAL"):
            blockers.extend(mismatch_report.blocker_messages)
    if evaluation.escalation_required:
        blockers.extend(evaluation.escalation_reasons)

    if blockers:
        return redact_obj({
            "artifact": "mock_form",
            "session_id": session_id,
            "finalized": False,
            "status": "BLOCKED_PENDING",
            "watermark": "ADVISORY & DRAFT ONLY — NOT FINALIZED",
            "form_type": evaluation.form,
            "blockers": blockers,
            "message_hinglish": (
                "Mock Form abhi finalize nahi ho sakta — pehle missing documents upload karein "
                "aur HIGH mismatch errors fix karein."
            ),
            "submitted_to_foscos": False,
        })

    return redact_obj({
        "artifact": "mock_form",
        "session_id": session_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "finalized": True,
        "status": "DRAFT_READY",
        "watermark": "ADVISORY & DRAFT ONLY — NOT SUBMITTED TO FOSCOS",
        "form_type": evaluation.form,
        "pathway": evaluation.pathway.value,
        "estimated_govt_fee_inr": evaluation.annual_fee_inr,
        "validity_model": evaluation.validity_model,
        "fields": {
            "applicant_name": facts.owner_name,
            "business_entity_name": facts.business_name,
            "state": facts.state,
            "city": facts.city,
            "kind_of_business": facts.kob,
            "annual_turnover_inr": facts.annual_turnover_inr,
            "is_ecommerce": facts.is_ecommerce,
            "id_proof_reference": "[PAN_REDACTED]",
        },
        "submitted_to_foscos": False,
    })


def export_mock_form_pdf(form_data: Dict[str, Any]) -> bytes:
    status_color = "#E11D48" if not form_data.get("finalized") else "#0D9488"
    body_html = (
        f"<ul>{''.join(f'<li>{b}</li>' for b in form_data.get('blockers', []))}</ul>"
        if not form_data.get("finalized")
        else f"<pre>{form_data.get('fields', {})}</pre>"
    )
    html = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Mock Form</title>
<style>body{{font-family:'Segoe UI',Arial,sans-serif;margin:24px;color:#1E293B;}}
.hdr{{background:#161622;color:#fff;padding:16px;border-top:5px solid {status_color};border-radius:6px;}}</style>
</head><body><div class='hdr'><h1>Draft Mock {form_data.get('form_type') or 'Form'}</h1>
<p>Status: <strong>{form_data['status']}</strong> · {form_data['watermark']}</p></div>
{body_html}</body></html>"""
    return render_html_to_pdf_bytes(html, title="KhaadyaSetu Mock Form")
