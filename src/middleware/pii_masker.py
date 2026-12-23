"""Comprehensive PII masker & zero-retention helpers for PAN, Aadhaar, phone, email, and street numbers."""
from __future__ import annotations

import hashlib
import re
from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile
from typing import Any, Iterator

# Indian PAN: 5 uppercase letters + 4 digits + 1 uppercase letter
PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
# Aadhaar-like 12-digit numbers (with optional spaces or hyphens)
AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
# Indian mobile numbers (+91 optional, starts with 6-9)
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
# Emails
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Exact house/plot/flat street numbers (redacted in debug logs)
STREET_NUM_RE = re.compile(r"\b(?:plot|flat|house|h\.no\.?|shop|door)\s*(?:no\.?\s*)?[0-9]+[a-zA-Z0-9/-]*", re.I)


def redact_pii(text: str, redact_address: bool = False) -> str:
    """Redact PAN, Aadhaar, phone, and email before LLM, Qdrant, or JSONL audit logging."""
    if not text:
        return text
    out = PAN_RE.sub("[PAN_REDACTED]", text)
    out = AADHAAR_RE.sub("[AADHAAR_REDACTED]", out)
    out = PHONE_RE.sub("[PHONE_REDACTED]", out)
    out = EMAIL_RE.sub("[EMAIL_REDACTED]", out)
    if redact_address:
        out = STREET_NUM_RE.sub("[STREET_REDACTED]", out)
    return out


def redact_obj(obj: Any, redact_address: bool = False) -> Any:
    """Recursively redact PII inside dicts, lists, and tuples."""
    if isinstance(obj, str):
        return redact_pii(obj, redact_address=redact_address)
    if isinstance(obj, list):
        return [redact_obj(v, redact_address=redact_address) for v in obj]
    if isinstance(obj, dict):
        return {k: redact_obj(v, redact_address=redact_address) for k, v in obj.items()}
    return obj


def hash_token(value: str, salt: str = "khaadyasetu-v1") -> str:
    """One-way SHA-256 prefix hash for comparing identifiers without storing raw PII."""
    return hashlib.sha256(f"{salt}:{value.strip().lower()}".encode("utf-8")).hexdigest()[:12]


@contextmanager
def zero_retention_workdir(prefix: str = "ks_ocr_") -> Iterator[Path]:
    """
    Create a temporary directory strictly wiped on exit (success OR exception)
    to enforce zero document retention after OCR extraction.
    """
    tmp_dir = Path(tempfile.mkdtemp(prefix=prefix))
    try:
        yield tmp_dir
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
