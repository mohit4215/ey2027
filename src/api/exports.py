"""FastAPI router for streaming JSON/PDF Decision Pack, Mock Form, Diff Summary & Escalation Memo."""
from __future__ import annotations

from typing import Any, Dict, Literal
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, Response

from src.api.documents import SESSION_MISMATCH
from src.exporters.decision_pack import build_decision_pack_json, export_decision_pack_pdf
from src.exporters.diff_summary import build_diff_summary_json, export_diff_summary_pdf
from src.exporters.escalation_memo import build_escalation_memo_json, export_escalation_memo_pdf
from src.exporters.mock_forms import build_mock_form_json, export_mock_form_pdf
from src.policy_engine.engine import PolicyEngine
from src.policy_engine.models import BusinessFacts, EvaluationResult, PathwayDiff

router = APIRouter(prefix="/api/v1/export", tags=["exports"])
engine = PolicyEngine()

# In-memory session state store (populated by /api/v1/turn)
SESSION_STATES: Dict[str, Dict[str, Any]] = {}


def _get_session_context(session_id: str) -> Dict[str, Any]:
    ctx = SESSION_STATES.get(session_id)
    if ctx:
        return ctx
    # Default safe context if queried directly
    facts = BusinessFacts()
    return {"facts": facts, "evaluation": engine.evaluate(facts), "diff": None}


@router.get("/{session_id}/{artifact}")
def export_artifact(
    session_id: str,
    artifact: Literal["decision_pack", "mock_form", "diff_summary", "escalation_memo"],
    format: Literal["json", "pdf"] = Query("json"),
) -> Response:
    ctx = _get_session_context(session_id)
    facts: BusinessFacts = ctx["facts"]
    ev: EvaluationResult = ctx["evaluation"]
    diff: PathwayDiff | None = ctx.get("diff")
    mismatch = SESSION_MISMATCH.get(session_id)

    if artifact == "decision_pack":
        data = build_decision_pack_json(session_id, facts, ev, mismatch)
        pdf_fn = export_decision_pack_pdf
    elif artifact == "mock_form":
        data = build_mock_form_json(session_id, facts, ev, mismatch)
        pdf_fn = export_mock_form_pdf
    elif artifact == "diff_summary":
        data = build_diff_summary_json(session_id, diff)
        pdf_fn = export_diff_summary_pdf
    elif artifact == "escalation_memo":
        data = build_escalation_memo_json(session_id, facts, ev, mismatch)
        pdf_fn = export_escalation_memo_pdf
    else:
        raise HTTPException(status_code=404, detail="Unknown artifact")

    if format == "json":
        return JSONResponse(content=data)
    pdf_bytes = pdf_fn(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{session_id}_{artifact}.pdf"'},
    )
