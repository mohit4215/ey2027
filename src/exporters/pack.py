"""JSON & printable HTML/PDF exporters for Decision Pack, Mock Form A/B, and Escalation Memo."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from src.middleware.pii_audit import mask_pii_obj
from src.policy_engine.models import BusinessFacts, EvaluationResult, PathwayDiff


def build_decision_pack(
    session_id: str,
    facts: BusinessFacts,
    evaluation: EvaluationResult,
    diff: Optional[PathwayDiff] = None,
    ocr_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build structured JSON Regulatory-Readiness Decision Pack."""
    pack = {
        "schema_version": "khaadyasetu.decision_pack.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "status": "ESCALATION_REQUIRED" if evaluation.escalation_required else (
            "READY_FOR_MOCK_FILING" if evaluation.ready_for_mock_filing else "INCOMPLETE"
        ),
        "submission_mode": "DRAFT_ONLY_NOT_SUBMITTED",
        "facts": facts.model_dump(),
        "evaluation": evaluation.model_dump(),
        "pathway_diff": diff.model_dump() if diff else None,
        "anti_reversion_report": ocr_report,
        "mock_application_draft": (
            None if evaluation.escalation_required else {
                "form_type": evaluation.form,
                "pathway": evaluation.pathway.value,
                "estimated_govt_fee_inr": evaluation.annual_fee_inr,
                "validity_model": evaluation.validity_model,
                "applicant_entity": facts.business_name,
                "state": facts.state,
                "kind_of_business": facts.kob,
                "submitted_to_foscos": False,
            }
        ),
        "officer_escalation_memo": (
            {
                "memo_type": "FSSAI_OFFICIAL_CLARIFICATION_REQUEST",
                "reasons": evaluation.escalation_reasons,
                "confidence_score": evaluation.confidence,
                "recommended_action": (
                    "Submit this memo and supporting documents to the designated Food Safety Officer "
                    "or Regional FSSAI office for formal classification before paying FoSCoS fees."
                ),
            }
            if evaluation.escalation_required
            else None
        ),
    }
    return mask_pii_obj(pack)


def export_pack_json(pack: Dict[str, Any], out_path: Path | str) -> Path:
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(pack, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def render_pack_html(pack: Dict[str, Any]) -> str:
    """Render printable executive HTML (convertible to PDF via Chrome/WeasyPrint)."""
    ev = pack["evaluation"]
    facts = pack["facts"]
    status_color = "#E11D48" if pack["status"] == "ESCALATION_REQUIRED" else (
        "#0D9488" if pack["status"] == "READY_FOR_MOCK_FILING" else "#C98A00"
    )
    req_rows = "".join(
        f"<tr><td>{r['name']}</td><td><strong>{r['status']}</strong></td>"
        f"<td>{r['doc_status']}</td><td>{r['citation']}</td></tr>"
        for r in ev.get("requirements", [])
    )
    esc_block = ""
    if pack.get("officer_escalation_memo"):
        memo = pack["officer_escalation_memo"]
        reasons_li = "".join(f"<li>{x}</li>" for x in memo["reasons"])
        esc_block = (
            f"<div style='border:1px solid #E11D48;background:#FFF1F2;padding:12px;border-radius:6px;margin-top:14px;'>"
            f"<h3 style='color:#BE123C;margin:0 0 6px 0;'>Officer Escalation Memo</h3>"
            f"<ul>{reasons_li}</ul>"
            f"<p><strong>Recommended Action:</strong> {memo['recommended_action']}</p></div>"
        )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>KhaadyaSetu Decision Pack</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; color:#1E293B; margin:24px; font-size:12px; }}
  .hdr {{ background:#161622; color:#fff; padding:16px 20px; border-top:5px solid #FFE600; border-radius:6px; }}
  .badge {{ display:inline-block; background:{status_color}; color:#fff; padding:3px 10px; border-radius:4px; font-weight:700; font-size:11px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:10px; }}
  th {{ background:#161622; color:#fff; padding:6px 8px; text-align:left; font-size:11px; }}
  td {{ border:1px solid #E2E8F0; padding:6px 8px; font-size:11px; vertical-align:top; }}
</style></head><body>
<div class="hdr">
  <h1 style="margin:0;font-size:20px;">KhaadyaSetu · Regulatory-Readiness Decision Pack</h1>
  <p style="margin:4px 0 8px 0;color:#CBD5E1;">Session: {pack['session_id']} · Policy v{ev['policy_version']} (Eff. {ev['effective_date']})</p>
  <span class="badge">{pack['status']}</span>
</div>
<h3>Business Facts Summary</h3>
<p><strong>Entity:</strong> {facts.get('business_name') or '—'} | <strong>State:</strong> {facts.get('state') or '—'} |
<strong>KoB:</strong> {facts.get('kob') or '—'} | <strong>Turnover:</strong> ₹{(facts.get('annual_turnover_inr') or 0):,} |
<strong>E-Commerce:</strong> {facts.get('is_ecommerce')}</p>
<h3>Pathway Determination (Deterministic)</h3>
<p><strong>Pathway:</strong> {ev['pathway']} ({ev.get('form') or '—'}) | <strong>Est. Fee:</strong> {ev.get('fee_range_inr') or '—'} |
<strong>Validity:</strong> {ev['validity_model']} | <strong>Confidence:</strong> {ev['confidence']}</p>
<p><em>Rule ID: {ev['primary_rule_id']} — {ev['primary_citation']}</em></p>
<h3>Checklist &amp; 4-State Requirements</h3>
<table><thead><tr><th>Requirement</th><th>Status</th><th>Doc Status</th><th>Official Citation</th></tr></thead>
<tbody>{req_rows or '<tr><td colspan="4">Unresolved — requires official FSSAI clarification.</td></tr>'}</tbody></table>
{esc_block}
<p style="margin-top:18px;font-size:10px;color:#64748B;"><strong>DISCLAIMER:</strong> {ev['advisory_disclaimer']}</p>
</body></html>"""
