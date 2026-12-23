"""Exporter 3: Side-by-side Pathway-Flip Diff Summary (JSON + PDF)."""
from __future__ import annotations

from typing import Any, Dict, Optional

from src.exporters.pdf_renderer import render_html_to_pdf_bytes
from src.policy_engine.models import PathwayDiff


def build_diff_summary_json(session_id: str, diff: Optional[PathwayDiff]) -> Dict[str, Any]:
    if diff is None:
        return {
            "artifact": "diff_summary",
            "session_id": session_id,
            "pathway_changed": False,
            "summary": "No pathway flip recorded in this session yet.",
        }
    return {
        "artifact": "diff_summary",
        "session_id": session_id,
        **diff.model_dump(),
    }


def export_diff_summary_pdf(data: Dict[str, Any]) -> bytes:
    added = "".join(f"<li>+ {d}</li>" for d in data.get("added_documents", []))
    html = f"""<!DOCTYPE html><html><head><meta charset='utf-8'><title>Pathway-Flip Diff</title>
<style>body{{font-family:'Segoe UI',Arial,sans-serif;margin:24px;color:#1E293B;}}
.hdr{{background:#161622;color:#fff;padding:16px;border-top:5px solid #FFE600;border-radius:6px;}}</style>
</head><body><div class='hdr'><h1>Pathway-Flip Diff Summary</h1>
<p>{data.get('summary','')}</p></div>
<p><strong>Previous:</strong> {data.get('previous_pathway','—')} → <strong>New:</strong> {data.get('new_pathway','—')}</p>
<p><strong>Fee Delta:</strong> ₹{data.get('fee_delta_inr',0):,}</p>
<h3>Added Mandatory Documents</h3><ul>{added or '<li>None</li>'}</ul></body></html>"""
    return render_html_to_pdf_bytes(html, title="KhaadyaSetu Pathway-Flip Diff")
