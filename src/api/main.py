"""Hardened FastAPI server for KhaadyaSetu with CORS allowlist, rate limiting, security headers & zero-retention upload."""
from __future__ import annotations

import asyncio
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from src.api.documents import router as documents_router
from src.api.exports import SESSION_STATES, router as exports_router
from src.audio.sarvam import SarvamVoiceClient
from src.audio.stt_saaras import SaarasSTTClient
from src.audio.tts_bulbul import BulbulTTSClient
from src.exporters.pack import build_decision_pack, render_pack_html
from src.graph.pipeline import KhaadyaSetuGraph, KhaadyaSetuState
from src.graph.state_machine import KhaadyaSetuOrchestrator
from src.middleware.input_guard import check_audio_duration
from src.ocr.upload_validator import (
    UploadValidationError,
    process_upload_zero_retention,
)
from src.policy_engine.models import BusinessFacts, EvaluationResult, PathwayDiff

# ── Security Configuration (env-driven, zero hardcoded secrets) ──────────────
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:8000,http://localhost:8000").split(",")
    if o.strip() and o.strip() != "*"
]
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "60"))
MAX_WS_CONNECTIONS = int(os.getenv("MAX_WS_CONNECTIONS", "50"))
WS_IDLE_TIMEOUT_SEC = int(os.getenv("WS_IDLE_TIMEOUT_SEC", "120"))


class SlidingWindowRateLimiter:
    """Lightweight per-IP / per-session sliding window rate limiter."""

    def __init__(self, limit_per_minute: int = 60) -> None:
        self.limit = limit_per_minute
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > 60.0:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


rate_limiter = SlidingWindowRateLimiter(RATE_LIMIT_PER_MIN)
_active_ws_count = 0

app = FastAPI(
    title="KhaadyaSetu API",
    description="Voice-First Hinglish Navigator for Indian MSME FSSAI Compliance (April 2026 Reform)",
    version="0.2.0",
)

# Strict CORS allowlist (never '*' in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["http://127.0.0.1:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Session-Id"],
)
app.include_router(documents_router)
app.include_router(exports_router)


@app.middleware("http")
async def security_headers_and_rate_limit(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    session_key = request.headers.get("X-Session-Id", "")
    if request.url.path.startswith("/api/"):
        if not rate_limiter.allow(f"ip:{client_ip}") or (
            session_key and not rate_limiter.allow(f"sess:{session_key}")
        ):
            return JSONResponse(
                status_code=429,
                content={
                    "error": "RATE_LIMITED",
                    "message_hinglish": "Bahut zyada requests aa rahi hain. Kripya ek minute baad try karein.",
                },
            )
    try:
        response = await call_next(request)
    except Exception:
        # Never leak stack traces or environment secrets to clients
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_ERROR",
                "message_hinglish": "Server par temporary samasya aayi hai. Kripya thodi der baad try karein.",
            },
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


orchestrator = KhaadyaSetuOrchestrator()
graph = KhaadyaSetuGraph()
voice_client = SarvamVoiceClient()
stt_client = SaarasSTTClient()
tts_client = BulbulTTSClient()
FRONTEND_HTML = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


class V1TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(default="v1-session", max_length=64)
    turn_id: int = Field(default=1, ge=1)
    user_text: str = ""
    audio_seconds: float = Field(default=0.0, ge=0.0)
    current_facts: Optional[BusinessFacts] = None
    previous_verdict: Optional[EvaluationResult] = None
    documents: Optional[List[Dict[str, str]]] = None


class TurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(default="demo-session", max_length=64)
    user_text: str
    current_facts: Optional[BusinessFacts] = None
    documents: Optional[List[Dict[str, str]]] = None


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "khaadyasetu",
        "policy_version": orchestrator.engine.rules["version"],
        "voice_mock_mode": voice_client.mock_mode,
    }


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> str:
    if FRONTEND_HTML.exists():
        return FRONTEND_HTML.read_text(encoding="utf-8")
    return "<h1>KhaadyaSetu API running</h1>"


@app.post("/api/v1/turn")
async def process_v1_turn(req: V1TurnRequest) -> Dict[str, Any]:
    audio_guard = check_audio_duration(req.audio_seconds)
    if not audio_guard.allowed:
        return {
            "refused": True,
            "blocked_reason": audio_guard.blocked_reason,
            "reply_hinglish": audio_guard.refusal_hinglish,
        }
    stt = await stt_client.transcribe(audio_seconds=req.audio_seconds, text_hint=req.user_text)
    state = KhaadyaSetuState(
        session_id=req.session_id,
        turn_id=req.turn_id,
        raw_input=stt.transcript,
        facts=req.current_facts or BusinessFacts(),
        previous_verdict=req.previous_verdict,
        ocr_documents=req.documents or [],
    )
    out = graph.run(state, stt_ms=stt.stt_ms, extra_cost_inr=stt.est_cost_inr)
    if out.policy_verdict is not None:
        SESSION_STATES[req.session_id] = {
            "facts": out.facts,
            "evaluation": out.policy_verdict,
            "diff": out.pathway_flip_diff,
        }
    tts = await tts_client.synthesize(out.reply_hinglish)
    out.latency_breakdown_ms["tts_ttfb_ms"] = tts.tts_ttfb_ms
    out.est_cost_inr = round(out.est_cost_inr + tts.est_cost_inr, 4)
    return {"stt": stt.model_dump(), "state": out.model_dump(), "tts": tts.model_dump()}


@app.websocket("/api/v1/voice")
async def ws_v1_voice(ws: WebSocket) -> None:
    global _active_ws_count
    if _active_ws_count >= MAX_WS_CONNECTIONS:
        await ws.close(code=1013, reason="Max concurrent voice sessions reached")
        return
    _active_ws_count += 1
    await ws.accept()
    facts = BusinessFacts()
    prev_verdict: Optional[EvaluationResult] = None
    turn_id = 0
    session_id = "ws-v1"
    try:
        while True:
            payload = await asyncio.wait_for(ws.receive_json(), timeout=WS_IDLE_TIMEOUT_SEC)
            session_id = str(payload.get("session_id", session_id))[:64]
            audio_sec = float(payload.get("audio_seconds", 0.0))
            audio_guard = check_audio_duration(audio_sec)
            if not audio_guard.allowed:
                await ws.send_json({"error": audio_guard.blocked_reason, "reply_hinglish": audio_guard.refusal_hinglish})
                continue
            turn_id += 1
            stt = await stt_client.transcribe(audio_seconds=audio_sec, text_hint=str(payload.get("text", "")))
            state = KhaadyaSetuState(
                session_id=session_id,
                turn_id=turn_id,
                raw_input=stt.transcript,
                facts=facts,
                previous_verdict=prev_verdict,
                ocr_documents=payload.get("documents", []),
            )
            out = graph.run(state, stt_ms=stt.stt_ms, extra_cost_inr=stt.est_cost_inr)
            facts = out.facts
            prev_verdict = out.policy_verdict
            chunks = [c async for c in tts_client.stream_chunks(out.reply_hinglish)]
            await ws.send_json({"stt": stt.model_dump(), "state": out.model_dump(), "tts_chunks": chunks})
    except (WebSocketDisconnect, asyncio.TimeoutError):
        return
    finally:
        _active_ws_count = max(0, _active_ws_count - 1)


@app.post("/api/turn")
def process_turn(req: TurnRequest) -> Dict[str, Any]:
    res = orchestrator.handle_turn(
        session_id=req.session_id,
        user_text=req.user_text,
        current_facts=req.current_facts,
        documents=req.documents,
    )
    res["tts"] = voice_client.synthesize(res["reply_hinglish"])
    return res


@app.post("/api/upload")
async def upload_document(request: Request) -> Dict[str, Any]:
    """
    Zero-retention document upload endpoint.
    Validates magic bytes (PDF/JPEG/PNG), size (<=5MB), EXIF stripping & PDF encryption.
    """
    filename = request.headers.get("X-Filename", "document")
    data = await request.body()
    try:
        result, tmp_dir = process_upload_zero_retention(data, filename=filename)
        return {
            "accepted": True,
            "zero_retention_wiped": not tmp_dir.exists(),
            **result,
        }
    except UploadValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"error": exc.code, "message_hinglish": exc.message_hinglish},
        )


@app.post("/api/decision-pack")
def generate_decision_pack(req: TurnRequest) -> Dict[str, Any]:
    res = orchestrator.handle_turn(
        session_id=req.session_id,
        user_text=req.user_text,
        current_facts=req.current_facts,
        documents=req.documents,
    )
    if res.get("refused") or not res.get("evaluation"):
        return res
    facts = BusinessFacts(**res["facts"])
    ev = EvaluationResult(**res["evaluation"])
    diff = PathwayDiff(**res["diff"]) if res.get("diff") else None
    pack = build_decision_pack(req.session_id, facts, ev, diff, res.get("ocr_report"))
    return {"pack": pack, "html": render_pack_html(pack)}


@app.websocket("/ws/voice")
async def ws_voice(ws: WebSocket) -> None:
    global _active_ws_count
    if _active_ws_count >= MAX_WS_CONNECTIONS:
        await ws.close(code=1013, reason="Max concurrent voice sessions reached")
        return
    _active_ws_count += 1
    await ws.accept()
    facts = BusinessFacts()
    session_id = "ws-session"
    try:
        while True:
            payload = await asyncio.wait_for(ws.receive_json(), timeout=WS_IDLE_TIMEOUT_SEC)
            session_id = str(payload.get("session_id", session_id))[:64]
            audio_sec = float(payload.get("audio_seconds", 0.0))
            audio_guard = check_audio_duration(audio_sec)
            if not audio_guard.allowed:
                await ws.send_json({"error": audio_guard.blocked_reason, "reply_hinglish": audio_guard.refusal_hinglish})
                continue
            text = str(payload.get("text", ""))
            docs = payload.get("documents", [])
            stt = voice_client.transcribe(text_hint=text)
            res = orchestrator.handle_turn(session_id, stt["transcript"], facts, docs)
            facts = BusinessFacts(**res["facts"])
            tts = voice_client.synthesize(res["reply_hinglish"])
            await ws.send_json({"stt": stt, "turn": res, "tts": tts})
    except (WebSocketDisconnect, asyncio.TimeoutError):
        return
    finally:
        _active_ws_count = max(0, _active_ws_count - 1)
