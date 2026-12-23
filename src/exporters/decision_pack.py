"""Exporter 1: Regulatory-Readiness Decision Pack (JSON + print-ready PDF)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from src.exporters.pdf_renderer import render_html_to_pdf_bytes
from src.middleware.pii_masker import redact_obj
from src.ocr.mismatch_shield import MismatchReport
from src.policy_engine.models import BusinessFacts, EvaluationResult


def build_decision_pack_json(
    session_id: str,
    facts: BusinessFacts,
    evaluation: EvaluationResult,
    mismatch_report: Optional[MismatchReport] = None,
) -> Dict[str, Any]:
    blocks = bool(mismatch_report and mismatch_report.blocks_mock_filing)
    status = "ESCALATION_REQUIRED" if (evaluation.escalation_required or blocks) else (
        "READY_FOR_MOCK_FILING" if evaluation.ready_for_mock_filing else "INCOMPLETE"
    )
    return redact_obj({
        "artifact": "decision_pack",
        "watermark": "ADVISORY & DRAFT ONLY — NOT SUBMITTED TO FOSCOS",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "status": status,
        "policy_version": evaluation.policy_version,
        "effective_date": evaluation.effective_date,
        "validity_note": evaluation.annual_compliance_note,
        "facts": facts.model_dump(),
        "pathway": evaluation.pathway.value,
        "form": evaluation.form,
        "fee_range_inr": evaluation.fee_range_inr,
        "primary_rule_id": evaluation.primary_rule_id,
        "primary_citation": evaluation.primary_citation,
        "confidence": evaluation.confidence,
        "requirements": [r.model_dump() for r in evaluation.requirements],
        "anti_reversion_status": mismatch_report.model_dump() if mismatch_report else None,
        "advisory_disclaimer": evaluation.advisory_disclaimer,
    })


def render_decision_pack_html(pack: Dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{r['name']}</td><td><strong>{r['status']}</strong></td>"
        f"<td>{r['doc_status']}</td><td>{r['citation']}</td></tr>"
        for r in pack.get("requirements", [])
    )
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Decision Pack</title>
<style>body{{font-family:'Segoe UI',Arial,sans-serif;margin:24px;color:#1E293B;font-size:11.5px;}}
.hdr{{background:#161622;color:#fff;padding:16px;border-top:5px solid #FFE600;border-radius:6px;}}
.wm{{display:inline-block;background:#FFE600;color:#161622;font-weight:800;font-size:9px;padding:3px 8px;border-radius:3px;}}
table{{width:100%;border-collapse:collapse;margin-top:10px;}}
th{{background:#161622;color:#fff;padding:6px;text-align:left;}}td{{border:1px solid #E2E8F0;padding:6px;}}</style>
</head><body><div class='hdr'><span class='wm'>{pack['watermark']}</span>
<h1 style='margin:6px 0 2px;'>KhaadyaSetu · Regulatory-Readiness Decision Pack</h1>
<p style='margin:0;color:#CBD5E1;'>Session: {pack['session_id']} · Policy v{pack['policy_version']} (Eff. {pack['effective_date']})</p></div>
<p><strong>Status:</strong> {pack['status']} | <strong>Pathway:</strong> {pack['pathway']} ({pack['form'] or '—'}) |
<strong>Fee:</strong> {pack['fee_range_inr'] or '—'} | <strong>Confidence:</strong> {pack['confidence']}</p>
<p><em>{pack['primary_rule_id']}: {pack['primary_citation']}</em></p>
<p><strong>Perpetual Validity Note:</strong> {pack['validity_note']}</p>
<table><thead><tr><th>Requirement</th><th>Status</th><th>Doc Status</th><th>Official Citation</th></tr></thead>
<tbody>{rows or '<tr><td colspan="4">UNRESOLVED — official clarification required.</td></tr>'}</tbody></table>
<p style='margin-top:16px;font-size:10px;color:#64748B;'>{pack['advisory_disclaimer']}</p></body></html>"""


def export_decision_pack_pdf(pack: Dict[str, Any]) -> bytes:
    return render_html_to_pdf_bytes(render_decision_pack_html(pack), title="KhaadyaSetu Decision Pack")
