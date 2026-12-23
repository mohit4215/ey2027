"""Structured append-only JSONL telemetry & PII-masked audit logger for Phase 2 turns."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.middleware.pii_masker import redact_obj


class TelemetryAuditLogger:
    """Writes PII-redacted turn telemetry including latency breakdown & INR cost."""

    def __init__(self, log_path: Path | str = "logs/audit.jsonl") -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_turn(
        self,
        session_id: str,
        turn_id: int,
        extracted_facts: Dict[str, Any],
        policy_verdict: Optional[Dict[str, Any]],
        pathway_flip_diff: Optional[Dict[str, Any]],
        citations: List[Dict[str, Any]],
        latency_breakdown_ms: Dict[str, float],
        est_cost_inr: float,
        blocked_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "session_id": session_id,
            "turn_id": turn_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "blocked_reason": blocked_reason,
            "extracted_facts": redact_obj(extracted_facts, redact_address=True),
            "policy_verdict": redact_obj(policy_verdict, redact_address=True) if policy_verdict else None,
            "pathway_flip_diff": pathway_flip_diff,
            "citations": [{"id": c.get("id"), "source": c.get("source")} for c in citations],
            "latency_breakdown_ms": latency_breakdown_ms,
            "est_cost_inr": round(est_cost_inr, 4),
        }
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record
