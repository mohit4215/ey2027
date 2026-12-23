"""PII masking middleware (PAN / Aadhaar) & append-only JSONL audit logger."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

# Indian PAN: 5 uppercase letters + 4 digits + 1 uppercase letter
PAN_PATTERN = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
# Indian Aadhaar: 12 digits (with optional spaces/dashes)
AADHAAR_PATTERN = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")


def mask_pii_text(text: str) -> str:
    """Mask PAN and Aadhaar numbers before logging or sending to an LLM."""
    if not text:
        return text
    masked = PAN_PATTERN.sub(lambda m: f"XXXXXX{m.group(1)[-4:]}", text)
    masked = AADHAAR_PATTERN.sub(lambda m: f"XXXX-XXXX-{m.group(3)}", masked)
    return masked


def mask_pii_obj(obj: Any) -> Any:
    """Recursively mask PII strings inside dicts/lists."""
    if isinstance(obj, str):
        return mask_pii_text(obj)
    if isinstance(obj, list):
        return [mask_pii_obj(v) for v in obj]
    if isinstance(obj, dict):
        return {k: mask_pii_obj(v) for k, v in obj.items()}
    return obj


class AuditLogger:
    """Append-only JSONL audit trail with automatic PII masking."""

    def __init__(self, log_path: Path | str = "logs/audit.jsonl") -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, session_id: str, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "session_id": session_id,
            "event_type": event_type,
            "payload": mask_pii_obj(payload),
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
