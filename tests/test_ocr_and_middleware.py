"""Tests for Anti-Reversion Shield, PII masking middleware, and FastAPI endpoints."""
from fastapi.testclient import TestClient
from src.api.main import app
from src.middleware.pii_audit import mask_pii_text
from src.ocr.shield import AntiReversionShield


def test_pii_masking_pan_and_aadhaar():
    raw = "My PAN is ABCDE1234F and Aadhaar is 1234 5678 9012."
    masked = mask_pii_text(raw)
    assert "ABCDE1234F" not in masked
    assert "[PAN_REDACTED]" in masked
    assert "1234 5678 9012" not in masked
    assert "[AADHAAR_REDACTED]" in masked


def test_ocr_shield_detects_address_punctuation_mismatch():
    shield = AntiReversionShield(strict_address_punctuation=True)
    rep = shield.check_documents([
        {"doc_type": "ELECTRICITY_BILL", "address": "Plot 14B, Vaishali Nagar, Jaipur"},
        {"doc_type": "RENT_AGREEMENT", "address": "Plot 14-B, Vaishali Nagar, Jaipur"},
    ])
    assert rep["mismatch_count"] == 1
    assert rep["reversion_risk_level"] == "HIGH"


def test_api_health_and_turn_endpoint():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["policy_version"] == "2026.04.01"

    t = client.post("/api/turn", json={
        "session_id": "api-test",
        "user_text": "Mera achaar business hai Jaipur mein, 40 lakh turnover hai.",
    })
    assert t.status_code == 200
    body = t.json()
    assert body["evaluation"]["pathway"] == "BASIC_REGISTRATION"
    assert "tts" in body
