"""Phase 3 exit-criteria tests: OCR Anti-Reversion Shield & JSON/PDF Exporters."""
import io
from fastapi.testclient import TestClient
from PIL import Image

from src.api.exports import SESSION_STATES
from src.api.main import app
from src.exporters.decision_pack import build_decision_pack_json, export_decision_pack_pdf
from src.exporters.escalation_memo import build_escalation_memo_json, export_escalation_memo_pdf
from src.exporters.mock_forms import build_mock_form_json
from src.ocr.extractor import ExtractedDocument, extract_document_zero_retention
from src.ocr.mismatch_shield import MismatchShield
from src.policy_engine import BusinessFacts, PolicyEngine


def _png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(13, 148, 136)).save(buf, format="PNG")
    return buf.getvalue()


def test_mismatch_recall_at_least_95_percent_on_20_pairs():
    shield = MismatchShield()
    caught = 0
    for i in range(20):
        pan = ExtractedDocument(
            doc_type="PAN",
            proprietor_name="Sunita Sharma",
            address_line="Plot 14-B, Vaishali Nagar, Jaipur",
            pincode="302021",
        )
        other_name = "Sunita Devi" if i % 2 == 0 else "Sunita Sharma"
        other_addr = "Plot 14B, Vaishali Nagar, Jaipur" if i % 2 == 1 else "Plot 14-B, Vaishali Nagar, Jaipur"
        udyam = ExtractedDocument(
            doc_type="UDYAM",
            proprietor_name=other_name,
            address_line=other_addr,
            pincode="302021",
        )
        rep = shield.check([pan, udyam])
        if rep.mismatch_count > 0:
            caught += 1
    assert caught / 20 >= 0.95


def test_missing_rent_and_water_test_blocks_mock_form():
    engine = PolicyEngine()
    shield = MismatchShield()
    facts = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices",
        owner_name="Sunita Sharma",
        state="Rajasthan",
        city="Jaipur",
        kob="MANUFACTURER",
        annual_turnover_inr=20_000_000,
        uses_water_as_ingredient=True,
    )
    ev = engine.evaluate(facts)
    rep = shield.check(
        [ExtractedDocument(doc_type="PAN", proprietor_name="Sunita Sharma")],
        required_doc_ids=[
            {"doc_type": "RENT_DEED", "name": "Rent Agreement / NOC", "format": "PDF", "authority": "Landlord"},
            {"doc_type": "WATER_TEST_REPORT", "name": "NABL Water Test Report", "format": "PDF", "authority": "NABL Lab"},
        ],
    )
    assert rep.blocks_mock_filing is True
    assert len(rep.missing_proofs) == 2

    mock = build_mock_form_json("p3-miss", facts, ev, rep)
    assert mock["finalized"] is False
    assert mock["status"] == "BLOCKED_PENDING"
    assert any("Rent Agreement" in b for b in mock["blockers"])
    assert any("NABL Water Test" in b for b in mock["blockers"])


def test_hybrid_plus_mismatch_generates_escalation_memo_json_and_pdf():
    engine = PolicyEngine()
    shield = MismatchShield()
    rep = shield.check([
        ExtractedDocument(doc_type="PAN", proprietor_name="Sunita Sharma", pincode="302021"),
        ExtractedDocument(doc_type="UDYAM", proprietor_name="Sunita Devi", pincode="302021"),
    ])
    facts = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices",
        owner_name="Sunita Sharma",
        state="Rajasthan",
        kob="MANUFACTURER",
        annual_turnover_inr=4_000_000,
        product_description="fermented achaar + herbal immunity powder",
    )
    ev = engine.evaluate(facts, ocr_blockers=rep.blocker_messages)
    memo = build_escalation_memo_json("p3-esc", facts, ev, rep)
    assert memo["pathway_status"] == "UNRESOLVED"
    assert len(memo["mismatch_evidence"]) == 1
    assert len(memo["ambiguity_and_blocker_reasons"]) >= 2

    pdf_bytes = export_escalation_memo_pdf(memo)
    assert pdf_bytes.startswith(b"%PDF-")

    pack = build_decision_pack_json("p3-esc", facts, ev, rep)
    assert pack["status"] == "ESCALATION_REQUIRED"
    assert export_decision_pack_pdf(pack).startswith(b"%PDF-")


def test_zero_retention_temp_dir_deleted_after_ocr():
    doc, wiped_dir = extract_document_zero_retention(
        _png_bytes(),
        filename="udyam.png",
        doc_type_hint="UDYAM",
        override_fields={
            "doc_type": "UDYAM",
            "proprietor_name": "Sunita Devi",
            "pan": "ABCDE1234F",
        },
    )
    assert not wiped_dir.exists()
    assert doc.pan_masked == "[PAN_REDACTED]"
    assert doc.proprietor_name == "Sunita Devi"


def test_api_v1_export_endpoints_json_and_pdf():
    engine = PolicyEngine()
    facts = BusinessFacts(kob="RETAILER", state="Rajasthan", annual_turnover_inr=4_000_000)
    SESSION_STATES["p3-api"] = {"facts": facts, "evaluation": engine.evaluate(facts), "diff": None}
    client = TestClient(app)

    r_json = client.get("/api/v1/export/p3-api/decision_pack?format=json")
    assert r_json.status_code == 200
    assert r_json.json()["artifact"] == "decision_pack"

    r_pdf = client.get("/api/v1/export/p3-api/decision_pack?format=pdf")
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF-")
