"""Deterministic Anti-Reversion Shield: pairwise cross-document fuzzy mismatch checker."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from src.ocr.extractor import ExtractedDocument

Severity = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]


def _norm(val: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", val.lower())).strip()


def _token_set_ratio(a: str, b: str) -> float:
    """Pure-Python token-set ratio (matches rapidfuzz semantics without extra deps)."""
    try:
        from rapidfuzz import fuzz  # type: ignore
        return round(fuzz.token_set_ratio(_norm(a), _norm(b)) / 100.0, 3)
    except ImportError:
        ta = " ".join(sorted(set(_norm(a).split())))
        tb = " ".join(sorted(set(_norm(b).split())))
        return round(SequenceMatcher(None, ta, tb).ratio(), 3)


class FieldMismatch(BaseModel):
    field: str
    severity: Severity
    doc_a: str
    value_a: str
    doc_b: str
    value_b: str
    similarity: float
    remediation_hinglish: str


class MissingProof(BaseModel):
    doc_id: str
    name: str
    status: str = "PENDING"
    format_hint: str
    issuing_authority: str
    remediation_hinglish: str


class MismatchReport(BaseModel):
    documents_checked: int
    reversion_risk_level: Severity
    mismatch_count: int
    mismatches: List[FieldMismatch] = Field(default_factory=list)
    missing_proofs: List[MissingProof] = Field(default_factory=list)
    blocks_mock_filing: bool = False
    confidence_penalty: float = 0.0
    blocker_messages: List[str] = Field(default_factory=list)
    summary_hinglish: str = ""


class MismatchShield:
    """Flags FoSCoS 30-day 'Reverted for Clarification' traps across uploaded MSME docs."""

    def check(
        self,
        docs: List[ExtractedDocument],
        required_doc_ids: Optional[List[Dict[str, str]]] = None,
    ) -> MismatchReport:
        mismatches: List[FieldMismatch] = []
        blockers: List[str] = []

        # Pairwise comparison across key identity & premises fields
        for i in range(len(docs)):
            for j in range(i + 1, len(docs)):
                da, db = docs[i], docs[j]

                # 1. Proprietor / owner name mismatch
                if da.proprietor_name and db.proprietor_name:
                    sim = _token_set_ratio(da.proprietor_name, db.proprietor_name)
                    if sim < 0.92:
                        msg = (
                            f"Name mismatch: {da.doc_type} ('{da.proprietor_name}') != "
                            f"{db.doc_type} ('{db.proprietor_name}'), similarity={sim}."
                        )
                        mismatches.append(FieldMismatch(
                            field="proprietor_name",
                            severity="HIGH",
                            doc_a=da.doc_type,
                            value_a=da.proprietor_name,
                            doc_b=db.doc_type,
                            value_b=db.proprietor_name,
                            similarity=sim,
                            remediation_hinglish=(
                                f"{da.doc_type} aur {db.doc_type} mein naam exact match hona chahiye "
                                "(e.g., Aadhaar/PAN correction ya Udyam update karein)."
                            ),
                        ))
                        blockers.append(msg)

                # 2. Address line discrepancy
                if da.address_line and db.address_line:
                    sim = _token_set_ratio(da.address_line, db.address_line)
                    raw_same = re.sub(r"\s+", " ", da.address_line.strip().lower()) == re.sub(
                        r"\s+", " ", db.address_line.strip().lower()
                    )
                    if not raw_same or sim < 0.92:
                        msg = (
                            f"Address mismatch: {da.doc_type} ('{da.address_line}') != "
                            f"{db.doc_type} ('{db.address_line}'), similarity={sim}."
                        )
                        mismatches.append(FieldMismatch(
                            field="address_line",
                            severity="HIGH",
                            doc_a=da.doc_type,
                            value_a=da.address_line,
                            doc_b=db.doc_type,
                            value_b=db.address_line,
                            similarity=sim,
                            remediation_hinglish=(
                                f"{da.doc_type} aur {db.doc_type} ka address character-by-character match karein "
                                "(plot number, spelling, hyphen check karein)."
                            ),
                        ))
                        blockers.append(msg)

                # 3. Pincode mismatch
                if da.pincode and db.pincode and da.pincode != db.pincode:
                    msg = f"Pincode mismatch: {da.doc_type} ({da.pincode}) != {db.doc_type} ({db.pincode})."
                    mismatches.append(FieldMismatch(
                        field="pincode",
                        severity="CRITICAL",
                        doc_a=da.doc_type,
                        value_a=da.pincode,
                        doc_b=db.doc_type,
                        value_b=db.pincode,
                        similarity=0.0,
                        remediation_hinglish="Dono documents mein pincode bilkul same hona zaroori hai.",
                    ))
                    blockers.append(msg)

        # Missing mandatory proofs check
        present_types = {d.doc_type for d in docs}
        missing_proofs: List[MissingProof] = []
        for req in required_doc_ids or []:
            doc_id = req.get("doc_type", req.get("id", "UNKNOWN"))
            if doc_id not in present_types:
                missing_proofs.append(MissingProof(
                    doc_id=doc_id,
                    name=req.get("name", doc_id),
                    format_hint=req.get("format", "PDF/JPEG (<5 MB)"),
                    issuing_authority=req.get("authority", "Relevant Authority"),
                    remediation_hinglish=(
                        f"{req.get('name', doc_id)} abhi missing hai. "
                        f"{req.get('authority', 'Authorized source')} se {req.get('format', 'PDF')} mein upload karein."
                    ),
                ))

        risk: Severity = "LOW"
        if any(m.severity == "CRITICAL" for m in mismatches):
            risk = "CRITICAL"
        elif any(m.severity == "HIGH" for m in mismatches):
            risk = "HIGH"
        elif mismatches:
            risk = "MEDIUM"

        blocks = len(missing_proofs) > 0 or risk in ("HIGH", "CRITICAL")
        penalty = round(min(0.65, 0.22 * len(mismatches) + 0.08 * len(missing_proofs)), 2)

        if not mismatches and not missing_proofs:
            summary = "Sabhi uploaded documents consistent hain — reversion risk LOW hai."
        else:
            summary = (
                f"{len(mismatches)} mismatch(es) aur {len(missing_proofs)} missing proof(s) mile hain. "
                "FoSCoS 30-day reversion se bachne ke liye pehle fix karein."
            )

        return MismatchReport(
            documents_checked=len(docs),
            reversion_risk_level=risk,
            mismatch_count=len(mismatches),
            mismatches=mismatches,
            missing_proofs=missing_proofs,
            blocks_mock_filing=blocks,
            confidence_penalty=penalty,
            blocker_messages=blockers,
            summary_hinglish=summary,
        )
