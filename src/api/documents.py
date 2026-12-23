"""FastAPI router for zero-retention document upload & Anti-Reversion Shield checks."""
from __future__ import annotations

from typing import Any, Dict, List
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from src.ocr.extractor import DocType, ExtractedDocument, extract_document_zero_retention
from src.ocr.mismatch_shield import MismatchReport, MismatchShield
from src.ocr.upload_validator import UploadValidationError

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
shield = MismatchShield()

# In-memory session document cache (normalized, zero-PII, no raw files retained)
SESSION_DOCS: Dict[str, List[ExtractedDocument]] = {}
SESSION_MISMATCH: Dict[str, MismatchReport] = {}


@router.post("/upload")
async def upload_and_check_document(
    session_id: str = Form("demo-session"),
    doc_type: DocType = Form("UNKNOWN"),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    data = await file.read()
    try:
        extracted, wiped_dir = extract_document_zero_retention(
            data=data,
            filename=file.filename or "document",
            doc_type_hint=doc_type,
        )
    except UploadValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"error": exc.code, "message_hinglish": exc.message_hinglish},
        )

    docs = SESSION_DOCS.setdefault(session_id, [])
    docs.append(extracted)
    report = shield.check(docs)
    SESSION_MISMATCH[session_id] = report

    return {
        "session_id": session_id,
        "zero_retention_wiped": not wiped_dir.exists(),
        "extracted": extracted.model_dump(),
        "mismatch_report": report.model_dump(),
    }
