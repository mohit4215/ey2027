"""PII masking middleware (PAN / Aadhaar) & append-only JSONL audit logger."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from src.middleware.pii_masker import redact_obj, redact_pii


def mask_pii_text(text: str) -> str:
    """Mask PAN, Aadhaar, phone, and email before logging or sending to an LLM."""
    return redact_pii(text, redact_address=False)


def mask_pii_obj(obj: Any) -> Any:
    """Recursively mask PII strings inside dicts/lists."""
    return redact_obj(obj, redact_address=False)


class AuditLogger:
    """Append-only JSONL audit trail with automatic PII redaction."""

    def __init__(self, log_path: Path | str = "logs/audit.jsonl") -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, session_id: str, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "event_type": event_type,
            "payload": redact_obj(payload, redact_address=True),
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
