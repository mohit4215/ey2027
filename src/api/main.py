"""FastAPI server for KhaadyaSetu with REST endpoints + WebSocket voice loop."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from src.audio.sarvam import SarvamVoiceClient
from src.exporters.pack import build_decision_pack, render_pack_html
from src.graph.state_machine import KhaadyaSetuOrchestrator
from src.policy_engine.models import BusinessFacts

app = FastAPI(
    title="KhaadyaSetu API",
    description="Voice-First Hinglish Navigator for Indian MSME FSSAI Compliance (April 2026 Reform)",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = KhaadyaSetuOrchestrator()
voice_client = SarvamVoiceClient()
FRONTEND_HTML = Path(__file__).resolve().parents[2] / "frontend" / "index.html"


class TurnRequest(BaseModel):
    session_id: str = "demo-session"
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
    from src.policy_engine.models import EvaluationResult, PathwayDiff
    facts = BusinessFacts(**res["facts"])
    ev = EvaluationResult(**res["evaluation"])
    diff = PathwayDiff(**res["diff"]) if res.get("diff") else None
    pack = build_decision_pack(req.session_id, facts, ev, diff, res.get("ocr_report"))
    return {"pack": pack, "html": render_pack_html(pack)}


@app.websocket("/ws/voice")
async def ws_voice(ws: WebSocket) -> None:
    await ws.accept()
    facts = BusinessFacts()
    session_id = "ws-session"
    try:
        while True:
            payload = await ws.receive_json()
            session_id = payload.get("session_id", session_id)
            text = payload.get("text", "")
            docs = payload.get("documents", [])
            stt = voice_client.transcribe(text_hint=text)
            res = orchestrator.handle_turn(session_id, stt["transcript"], facts, docs)
            facts = BusinessFacts(**res["facts"])
            tts = voice_client.synthesize(res["reply_hinglish"])
            await ws.send_json({"stt": stt, "turn": res, "tts": tts})
    except WebSocketDisconnect:
        return
