"""Anti-Reversion Shield: Cross-document OCR field normalizer & fuzzy mismatch detector."""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List

from src.middleware.pii_audit import mask_pii_text


def _norm(val: str) -> str:
    """Normalize text for comparison while retaining meaningful alphanumeric tokens."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", "", val.lower())).strip()


def _raw_clean(val: str) -> str:
    return re.sub(r"\s+", " ", val.strip().lower())


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()


class AntiReversionShield:
    """
    Compares extracted fields (owner_name, business_name, address, pan) across
    PAN, Electricity Bill, Rent Agreement, and Udyam certificates to flag
    FoSCoS 30-day 'Reverted for Clarification' risks BEFORE filing.
    """

    def __init__(self, strict_address_punctuation: bool = True) -> None:
        self.strict_address_punctuation = strict_address_punctuation

    def check_documents(self, docs: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Each doc dict may include: doc_type, owner_name, business_name, address, pan.
        Returns structured mismatch report + blocker_messages for PolicyEngine.
        """
        mismatches: List[Dict[str, Any]] = []
        blocker_messages: List[str] = []

        fields_to_check = ["owner_name", "business_name", "address", "pan"]
        for field in fields_to_check:
            present = [
                (d.get("doc_type", "DOC"), d[field])
                for d in docs
                if d.get(field)
            ]
            if len(present) < 2:
                continue

            base_doc, base_val = present[0]
            for other_doc, other_val in present[1:]:
                sim = similarity(base_val, other_val)
                raw_same = _raw_clean(base_val) == _raw_clean(other_val)

                is_mismatch = False
                severity = "HIGH"
                if field == "pan":
                    if _norm(base_val) != _norm(other_val):
                        is_mismatch = True
                        severity = "CRITICAL"
                elif field == "owner_name":
                    if sim < 0.92 or not raw_same:
                        is_mismatch = True
                        severity = "HIGH"
                elif field == "business_name":
                    if sim < 0.90:
                        is_mismatch = True
                        severity = "MEDIUM"
                elif field == "address":
                    if (self.strict_address_punctuation and not raw_same) or sim < 0.92:
                        is_mismatch = True
                        severity = "HIGH"

                if is_mismatch:
                    masked_base = mask_pii_text(base_val)
                    masked_other = mask_pii_text(other_val)
                    msg = (
                        f"Cross-doc {field} mismatch: {base_doc} ('{masked_base}') != "
                        f"{other_doc} ('{masked_other}') — similarity={round(sim, 2)}. "
                        f"High FoSCoS 30-day reversion risk!"
                    )
                    mismatches.append(
                        {
                            "field": field,
                            "severity": severity,
                            "doc_a": base_doc,
                            "value_a": masked_base,
                            "doc_b": other_doc,
                            "value_b": masked_other,
                            "similarity": round(sim, 2),
                            "message": msg,
                        }
                    )
                    blocker_messages.append(msg)

        risk_level = "LOW"
        if any(m["severity"] == "CRITICAL" for m in mismatches):
            risk_level = "CRITICAL"
        elif any(m["severity"] == "HIGH" for m in mismatches):
            risk_level = "HIGH"
        elif mismatches:
            risk_level = "MEDIUM"

        return {
            "documents_checked": len(docs),
            "reversion_risk_level": risk_level,
            "mismatch_count": len(mismatches),
            "mismatches": mismatches,
            "blocker_messages": blocker_messages,
        }
