"""Zero-retention document OCR extractor with PaddleOCR hook & deterministic local fallback."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, Field

from src.middleware.pii_masker import redact_pii
from src.ocr.upload_validator import process_upload_zero_retention

DocType = Literal["PAN", "ELECTRICITY_BILL", "RENT_DEED", "UDYAM", "WATER_TEST_REPORT", "UNKNOWN"]

PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
PIN_RE = re.compile(r"\b([1-9][0-9]{5})\b")


class ExtractedDocument(BaseModel):
    doc_type: DocType = "UNKNOWN"
    entity_name: Optional[str] = None
    proprietor_name: Optional[str] = None
    address_line: Optional[str] = None
    pincode: Optional[str] = None
    state: Optional[str] = None
    pan_masked: Optional[str] = None
    issue_date: Optional[str] = None
    provider: str = "mock-fallback"
    raw_text_redacted: str = Field(default="", repr=False)


def _extract_fields_from_text(text: str, doc_type_hint: DocType = "UNKNOWN") -> ExtractedDocument:
    """Parse normalized fields from OCR text without ever persisting raw PAN/Aadhaar."""
    pan_masked = None
    m_pan = PAN_RE.search(text)
    if m_pan:
        pan_masked = "[PAN_REDACTED]"

    pin_match = PIN_RE.search(text)
    pincode = pin_match.group(1) if pin_match else None

    # Best-effort key: value extraction
    def _kv(label_re: str) -> Optional[str]:
        m = re.search(rf"(?:{label_re})\s*[:=-]\s*([^\n,;]+)", text, re.I)
        return m.group(1).strip() if m else None

    doc_type: DocType = doc_type_hint
    low = text.lower()
    if doc_type == "UNKNOWN":
        if "udyam" in low:
            doc_type = "UDYAM"
        elif "electricity" in low or "jvvnl" in low or "discom" in low:
            doc_type = "ELECTRICITY_BILL"
        elif "rent" in low or "lease" in low or "noc" in low:
            doc_type = "RENT_DEED"
        elif "water" in low and "nabl" in low:
            doc_type = "WATER_TEST_REPORT"
        elif "income tax" in low or "permanent account" in low or m_pan:
            doc_type = "PAN"

    return ExtractedDocument(
        doc_type=doc_type,
        entity_name=_kv(r"entity(?:\s+name)?|business(?:\s+name)?|enterprise"),
        proprietor_name=_kv(r"proprietor|owner|applicant|name"),
        address_line=_kv(r"address|premises|location"),
        pincode=pincode,
        state=_kv(r"state"),
        pan_masked=pan_masked,
        issue_date=_kv(r"issue\s*date|date"),
        provider="local-text-parser",
        raw_text_redacted=redact_pii(text, redact_address=True)[:500],
    )


def extract_document_zero_retention(
    data: bytes,
    filename: str = "",
    doc_type_hint: DocType = "UNKNOWN",
    override_fields: Optional[Dict[str, Any]] = None,
) -> tuple[ExtractedDocument, Path]:
    """
    Validate magic bytes/size/EXIF, run PaddleOCR (if installed) or local fallback
    inside a guaranteed-wiped TemporaryDirectory, and return (ExtractedDocument, wiped_dir).
    """
    def _run(target: Path, ftype: str) -> Dict[str, Any]:
        if override_fields:
            payload = dict(override_fields)
            payload.pop("pan", None)
            payload.setdefault("doc_type", doc_type_hint)
            payload["pan_masked"] = "[PAN_REDACTED]" if override_fields.get("pan") else payload.get("pan_masked")
            return ExtractedDocument.model_validate(payload).model_dump()

        # Optional PaddleOCR path when available
        try:
            from paddleocr import PaddleOCR  # type: ignore
            ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            result = ocr.ocr(str(target), cls=True)
            lines = [line[1][0] for page in (result or []) for line in (page or [])]
            doc = _extract_fields_from_text("\n".join(lines), doc_type_hint)
            doc.provider = "paddleocr"
            return doc.model_dump()
        except Exception:
            pass

        # Lightweight PDF text extraction via PyMuPDF
        if ftype == "PDF":
            try:
                import pymupdf  # type: ignore
                pdf = pymupdf.open(str(target))
                try:
                    txt = "\n".join(page.get_text() for page in pdf)
                finally:
                    pdf.close()
                if txt.strip():
                    doc = _extract_fields_from_text(txt, doc_type_hint)
                    doc.provider = "pymupdf-text"
                    return doc.model_dump()
            except Exception:
                pass

        # Fallback: JSON payload embedded? No — return minimal valid doc metadata
        return ExtractedDocument(
            doc_type=doc_type_hint,
            provider="mock-fallback",
            raw_text_redacted=json.dumps({"filename": Path(filename).name, "type": ftype}),
        ).model_dump()

    raw_out, wiped_dir = process_upload_zero_retention(data, filename=filename, extractor_fn=_run)
    return ExtractedDocument.model_validate(raw_out), wiped_dir
