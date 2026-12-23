"""Sarvam AI Saaras STT & Bulbul V4 Flash TTS clients with deterministic mock fallback."""
from __future__ import annotations

import os
import time
from typing import Dict, Any
import httpx


class SarvamVoiceClient:
    """
    Wraps Sarvam AI Saaras STT (~₹0.50/min) and Bulbul V4 Flash TTS (~₹2/1K chars, <250ms).
    Automatically falls back to local mock mode when SARVAM_API_KEY is unset.
    """

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("SARVAM_API_KEY", "")
        self.mock_mode = not bool(self.api_key)
        self.stt_url = "https://api.sarvam.ai/speech-to-text"
        self.tts_url = "https://api.sarvam.ai/text-to-speech"

    def transcribe(self, audio_bytes: bytes | None = None, text_hint: str = "") -> Dict[str, Any]:
        """Transcribe Hinglish audio (with optional text_hint for mock/fallback)."""
        t0 = time.perf_counter()
        if self.mock_mode or not audio_bytes:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            return {
                "provider": "sarvam-saaras-mock",
                "transcript": text_hint,
                "language_code": "hi-IN",
                "code_mixed": True,
                "latency_ms": latency_ms,
                "target_latency_ms": 450,
            }
        headers = {"api-subscription-key": self.api_key}
        files = {"file": ("audio.wav", audio_bytes, "audio/wav")}
        data = {"model": "saaras:v2", "language_code": "hi-IN"}
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(self.stt_url, headers=headers, files=files, data=data)
            resp.raise_for_status()
            body = resp.json()
        return {
            "provider": "sarvam-saaras",
            "transcript": body.get("transcript", ""),
            "language_code": body.get("language_code", "hi-IN"),
            "code_mixed": True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "target_latency_ms": 450,
        }

    def synthesize(self, text: str, speaker: str = "anushka") -> Dict[str, Any]:
        """Synthesize Hinglish speech via Bulbul V4 Flash (mock metadata if no API key)."""
        t0 = time.perf_counter()
        if self.mock_mode:
            return {
                "provider": "sarvam-bulbul-v4-flash-mock",
                "text": text,
                "speaker": speaker,
                "audio_base64": None,
                "chars": len(text),
                "est_cost_inr": round((len(text) / 1000.0) * 2.0, 4),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
                "target_first_byte_ms": 240,
            }
        headers = {"api-subscription-key": self.api_key, "Content-Type": "application/json"}
        payload = {
            "inputs": [text],
            "target_language_code": "hi-IN",
            "speaker": speaker,
            "model": "bulbul:v4-flash",
        }
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(self.tts_url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()
        audios = body.get("audios", [])
        return {
            "provider": "sarvam-bulbul-v4-flash",
            "text": text,
            "speaker": speaker,
            "audio_base64": audios[0] if audios else None,
            "chars": len(text),
            "est_cost_inr": round((len(text) / 1000.0) * 2.0, 4),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            "target_first_byte_ms": 240,
        }
