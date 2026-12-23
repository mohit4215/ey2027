"""Phase 2 exit-criteria tests for KhaadyaSetu voice pipeline & 6-node deterministic graph."""
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.audio.stt_saaras import SaarasSTTClient
from src.audio.tts_bulbul import BhashiniTTSStub, BulbulTTSClient
from src.graph.pipeline import KhaadyaSetuGraph, KhaadyaSetuState
from src.policy_engine.models import PathwayTier, RequirementStatus


@pytest.mark.asyncio
async def test_phase2_exit_criteria_full_sunita_journey(tmp_path: Path):
    audit_file = tmp_path / "audit.jsonl"
    graph = KhaadyaSetuGraph(audit_log_path=str(audit_file))
    stt = SaarasSTTClient()
    tts = BulbulTTSClient()

    # 1. Initial turn -> Basic Registration (Form A, ₹100/yr)
    stt1 = await stt.transcribe(audio_seconds=6.0, text_hint="Mera achaar business hai Jaipur mein, saal ka 40 lakh turnover hai.")
    assert stt1.provider == "sarvam-saaras-mock"
    s1 = KhaadyaSetuState(session_id="p2-sunita", turn_id=1, raw_input=stt1.transcript)
    s1 = graph.run(s1, stt_ms=stt1.stt_ms, extra_cost_inr=stt1.est_cost_inr)
    tts1 = await tts.synthesize(s1.reply_hinglish)
    s1.latency_breakdown_ms["tts_ttfb_ms"] = tts1.tts_ttfb_ms

    assert s1.policy_verdict is not None
    assert s1.policy_verdict.pathway == PathwayTier.BASIC_REGISTRATION
    assert s1.policy_verdict.form == "Form A"
    assert s1.policy_verdict.annual_fee_inr == 100
    assert s1.route == "ASK_SLOT"  # asks uses_water_as_ingredient

    # 2. Follow-up flips Basic -> Central (+₹7,400 fee, +4 docs)
    stt2 = await stt.transcribe(
        audio_seconds=5.0,
        text_hint="Ab hum Amazon aur Swiggy pe bhi sell karne ki soch rahe hain.",
    )
    s2 = KhaadyaSetuState(
        session_id="p2-sunita",
        turn_id=2,
        raw_input=stt2.transcript,
        facts=s1.facts,
        previous_verdict=s1.policy_verdict,
    )
    s2 = graph.run(s2, stt_ms=stt2.stt_ms, extra_cost_inr=stt2.est_cost_inr)

    assert s2.route == "PATHWAY_FLIPPED"
    assert s2.policy_verdict.pathway == PathwayTier.CENTRAL_LICENSE
    assert s2.policy_verdict.form == "Form B"
    assert s2.policy_verdict.annual_fee_inr == 7500
    assert s2.pathway_flip_diff is not None
    assert s2.pathway_flip_diff.fee_delta_inr == 7400
    assert len(s2.pathway_flip_diff.added_documents) >= 4
    assert "+₹7,400 fee" in s2.pathway_flip_diff.summary

    # 3. Tatkal requested for manufacturing -> INAPPLICABLE deterministically
    s3 = KhaadyaSetuState(
        session_id="p2-sunita",
        turn_id=3,
        raw_input="Kya mujhe Tatkal license mil sakta hai?",
        facts=s2.facts,
        previous_verdict=s2.policy_verdict,
    )
    s3 = graph.run(s3)
    assert s3.policy_verdict.tatkal.status == RequirementStatus.INAPPLICABLE
    assert "Tatkal INAPPLICABLE" in s3.reply_hinglish

    # 4. Out-of-scope query refused without calling PolicyEngine
    s4 = KhaadyaSetuState(
        session_id="p2-sunita",
        turn_id=4,
        raw_input="GST return kaise file karu?",
        facts=s3.facts,
    )
    s4 = graph.run(s4)
    assert s4.guard_allowed is False
    assert s4.blocked_reason == "OUT_OF_SCOPE"
    assert s4.policy_verdict is None
    assert s4.route == "REFUSED"

    # 5. Latency budget & telemetry audit log verification
    total_local_ms = sum(s1.latency_breakdown_ms.values())
    assert total_local_ms < 1800.0
    lines = [json.loads(line) for line in audit_file.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 4
    assert lines[0]["latency_breakdown_ms"].keys() == {"stt_ms", "llm_ms", "policy_ms", "tts_ttfb_ms"}
    assert lines[3]["blocked_reason"] == "OUT_OF_SCOPE"


@pytest.mark.asyncio
async def test_bhashini_stub_adapter():
    stub = BhashiniTTSStub()
    res = await stub.synthesize("Namaste Jaipur!", language_code="hi-IN")
    assert res.provider == "bhashini-stub"
    assert res.est_cost_inr == 0.0


def test_api_v1_turn_endpoint():
    client = TestClient(app)
    r = client.post(
        "/api/v1/turn",
        json={
            "session_id": "v1-test",
            "turn_id": 1,
            "user_text": "Mera achaar business hai Jaipur mein, 40 lakh turnover hai.",
            "audio_seconds": 4.5,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["state"]["policy_verdict"]["pathway"] == "BASIC_REGISTRATION"
    assert body["tts"]["provider"].startswith("sarvam-bulbul")
