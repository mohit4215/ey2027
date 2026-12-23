"""Async Sarvam AI Saaras STT wrapper tuned for Hinglish (hi-en) & noisy shop/kitchen audio."""
from __future__ import annotations

import os
import re
import time
from typing import Any, Dict, List, Optional
import httpx
from pydantic import BaseModel, Field

CURRENCY_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(lakh|lac|lk|crore|cr|hazaar|thousand|rupay|rs|₹)?", re.I)


class DetectedNumber(BaseModel):
    raw: str
    value: float
    unit: Optional[str] = None
    ambiguous: bool = False
    confirmation_prompt_hi: Optional[str] = None


class STTResult(BaseModel):
    provider: str
    transcript: str
    language_code: str = "hi-IN"
    code_mixed: bool = True
    confidence: float = Field(ge=0.0, le=1.0)
    detected_numbers: List[DetectedNumber] = Field(default_factory=list)
    needs_number_confirmation: bool = False
    stt_ms: float = 0.0
    target_ms: float = 450.0
    est_cost_inr: float = 0.0


def detect_currency_numbers(text: str) -> List[DetectedNumber]:
    """Extract numeric/currency tokens and flag ambiguous lakh/crore mentions for confirmation."""
    found: List[DetectedNumber] = []
    for m in CURRENCY_NUM_RE.finditer(text):
        num = float(m.group(1))
        unit = m.group(2).lower() if m.group(2) else None
        raw = m.group(0).strip()
        # Flag ambiguous mentions: bare numbers >= 10 without unit, or decimal lakh/crore
        ambiguous = (unit is None and num >= 10) or (unit in ("lakh", "lac", "lk", "crore", "cr") and "." in m.group(1))
        prompt = None
        if ambiguous:
            prompt = f"Confirm karein: kya aapka matlab '{raw}' hai?"
        found.append(DetectedNumber(raw=raw, value=num, unit=unit, ambiguous=ambiguous, confirmation_prompt_hi=prompt))
    return found


class SaarasSTTClient:
    """Async Sarvam Saaras STT client with graceful offline mock fallback."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or os.getenv("SARVAM_API_KEY", "")
        self.mock_mode = not bool(self.api_key)
        self.endpoint = "https://api.sarvam.ai/speech-to-text"

    async def transcribe(
        self,
        audio_bytes: Optional[bytes] = None,
        audio_seconds: float = 0.0,
        text_hint: str = "",
        noisy_env: bool = False,
    ) -> STTResult:
        t0 = time.perf_counter()
        if self.mock_mode or not audio_bytes:
            transcript = text_hint.strip()
            nums = detect_currency_numbers(transcript)
            conf = 0.84 if noisy_env else 0.96
            stt_ms = round((time.perf_counter() - t0) * 1000, 2)
            est_cost = round((max(audio_seconds, 0.0) / 60.0) * 0.50, 4)
            return STTResult(
                provider="sarvam-saaras-mock",
                transcript=transcript,
                confidence=conf,
                detected_numbers=nums,
                needs_number_confirmation=any(n.ambiguous for n in nums),
                stt_ms=stt_ms,
                est_cost_inr=est_cost,
            )

        headers = {"api-subscription-key": self.api_key}
        files = {"file": ("turn.wav", audio_bytes, "audio/wav")}
        data = {"model": "saaras:v2", "language_code": "hi-IN"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(self.endpoint, headers=headers, files=files, data=data)
            resp.raise_for_status()
            body: Dict[str, Any] = resp.json()

        transcript = str(body.get("transcript", "")).strip()
        nums = detect_currency_numbers(transcript)
        stt_ms = round((time.perf_counter() - t0) * 1000, 2)
        est_cost = round((max(audio_seconds, 1.0) / 60.0) * 0.50, 4)
        return STTResult(
            provider="sarvam-saaras",
            transcript=transcript,
            language_code=str(body.get("language_code", "hi-IN")),
            confidence=float(body.get("confidence", 0.92)),
            detected_numbers=nums,
            needs_number_confirmation=any(n.ambiguous for n in nums),
            stt_ms=stt_ms,
            est_cost_inr=est_cost,
        )
