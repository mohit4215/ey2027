"""Async Sarvam Bulbul V4 Flash streaming TTS wrapper + Bhashini adapter stub."""
from __future__ import annotations

import os
import time
from typing import AsyncIterator, Optional, Protocol
import httpx
from pydantic import BaseModel


class TTSResult(BaseModel):
    provider: str
    text: str
    speaker: str
    language_code: str
    chars: int
    audio_base64: Optional[str] = None
    tts_ttfb_ms: float
    target_ttfb_ms: float = 240.0
    est_cost_inr: float


class RegionalTTSAdapter(Protocol):
    """Pluggable interface for regional Indian language expansion (e.g., Bhashini ULCA)."""

    async def synthesize(self, text: str, language_code: str = "hi-IN") -> TTSResult:
        ...


class BhashiniTTSStub:
    """Optional Bhashini adapter stub for future 22-language public-sector expansion."""

    def __init__(self, endpoint_url: Optional[str] = None) -> None:
        self.endpoint_url = endpoint_url or os.getenv("BHASHINI_TTS_URL", "")

    async def synthesize(self, text: str, language_code: str = "hi-IN") -> TTSResult:
        t0 = time.perf_counter()
        return TTSResult(
            provider="bhashini-stub",
            text=text,
            speaker="bhashini-default",
            language_code=language_code,
            chars=len(text),
            audio_base64=None,
            tts_ttfb_ms=round((time.perf_counter() - t0) * 1000, 2),
            target_ttfb_ms=500.0,
            est_cost_inr=0.0,  # Free for POC / govt pilots
        )


class BulbulTTSClient:
    """Async Sarvam Bulbul V4 Flash TTS client (<250ms first-byte target) with offline mock."""

    def __init__(self, api_key: Optional[str] = None) -> None:
        self.api_key = api_key or os.getenv("SARVAM_API_KEY", "")
        self.mock_mode = not bool(self.api_key)
        self.endpoint = "https://api.sarvam.ai/text-to-speech"

    async def synthesize(
        self,
        text: str,
        speaker: str = "anushka",
        language_code: str = "hi-IN",
    ) -> TTSResult:
        t0 = time.perf_counter()
        est_cost = round((len(text) / 1000.0) * 2.0, 4)
        if self.mock_mode:
            return TTSResult(
                provider="sarvam-bulbul-v4-flash-mock",
                text=text,
                speaker=speaker,
                language_code=language_code,
                chars=len(text),
                audio_base64=None,
                tts_ttfb_ms=round((time.perf_counter() - t0) * 1000, 2),
                est_cost_inr=est_cost,
            )

        headers = {"api-subscription-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "inputs": [text],
            "target_language_code": language_code,
            "speaker": speaker,
            "model": "bulbul:v4-flash",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(self.endpoint, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()

        audios = body.get("audios", [])
        return TTSResult(
            provider="sarvam-bulbul-v4-flash",
            text=text,
            speaker=speaker,
            language_code=language_code,
            chars=len(text),
            audio_base64=audios[0] if audios else None,
            tts_ttfb_ms=round((time.perf_counter() - t0) * 1000, 2),
            est_cost_inr=est_cost,
        )

    async def stream_chunks(self, text: str, speaker: str = "anushka") -> AsyncIterator[dict]:
        """Yield sentence-level streaming TTS frames for WebSocket playback."""
        parts = [p.strip() for p in text.replace("!", "!|").replace(".", ".|").split("|") if p.strip()]
        if not parts:
            parts = [text]
        for idx, chunk in enumerate(parts):
            res = await self.synthesize(chunk, speaker=speaker)
            yield {"chunk_index": idx, "is_last": idx == len(parts) - 1, **res.model_dump()}
