"""Tests for all 5 mandatory EY Techathon 7.0 PS 3 scenarios (Sunita Sharma persona)."""
from src.exporters.pack import build_decision_pack
from src.graph.state_machine import KhaadyaSetuOrchestrator
from src.ocr.shield import AntiReversionShield
from src.policy_engine import BusinessFacts, PathwayTier, PolicyEngine, RequirementStatus


def test_scenario_1_fact_change_flips_pathway():
    engine = PolicyEngine()
    before = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices",
        owner_name="Sunita Sharma",
        state="Rajasthan",
        city="Jaipur",
        kob="MANUFACTURER",
        annual_turnover_inr=4_000_000,
        uses_water_as_ingredient=False,
        is_ecommerce=False,
    )
    after = before.model_copy(update={"is_ecommerce": True})
    ev_before = engine.evaluate(before)
    ev_after = engine.evaluate(after)
    diff = engine.diff_evaluations(before, after, ev_before, ev_after)

    assert ev_before.pathway == PathwayTier.BASIC_REGISTRATION
    assert ev_after.pathway == PathwayTier.CENTRAL_LICENSE
    assert diff.pathway_changed is True
    assert diff.fee_delta_inr == 7400
    assert len(diff.added_documents) >= 4
    assert "+₹7,400 fee" in diff.summary


def test_scenario_2_missing_documents_block_mock_filing():
    engine = PolicyEngine()
    facts = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices",
        state="Rajasthan",
        kob="MANUFACTURER",
        annual_turnover_inr=20_000_000,
        uses_water_as_ingredient=True,
        uploaded_doc_ids=["ID_PROOF"],
    )
    ev = engine.evaluate(facts)
    assert ev.ready_for_mock_filing is False
    assert any("Water Testing Report" in d for d in ev.missing_documents)


def test_scenario_3_ambiguous_hybrid_product_unresolved():
    orch = KhaadyaSetuOrchestrator(audit_log_path="logs/test_audit.jsonl")
    res = orch.handle_turn(
        "s3",
        "Mera homemade fermented achaar + herbal immunity powder mix hai, Jaipur mein 40 lakh turnover.",
    )
    ev = res["evaluation"]
    assert ev["pathway"] == "UNRESOLVED"
    assert ev["escalation_required"] is True
    assert ev["confidence"] <= 0.42


def test_scenario_4_manufacturing_tatkal_ineligible():
    orch = KhaadyaSetuOrchestrator(audit_log_path="logs/test_audit.jsonl")
    res = orch.handle_turn(
        "s4",
        "Mera achaar factory hai Jaipur mein, 2 crore turnover hai. Kya Tatkal license mil sakta hai?",
    )
    assert res["evaluation"]["tatkal"]["status"] == RequirementStatus.INAPPLICABLE.value
    assert res["evaluation"]["pathway"] == PathwayTier.STATE_LICENSE.value


def test_scenario_5_mismatch_and_hybrid_triggers_escalation_memo():
    shield = AntiReversionShield()
    ocr = shield.check_documents([
        {"doc_type": "PAN", "owner_name": "Sunita Sharma", "address": "Plot 14-B Jaipur", "pan": "ABCDE1234F"},
        {"doc_type": "UDYAM", "owner_name": "Sunita Devi", "address": "Plot 14-B Jaipur", "pan": "ABCDE1234F"},
    ])
    assert ocr["mismatch_count"] >= 1
    assert ocr["reversion_risk_level"] == "HIGH"

    engine = PolicyEngine()
    facts = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices",
        owner_name="Sunita Sharma",
        state="Rajasthan",
        kob="MANUFACTURER",
        annual_turnover_inr=4_000_000,
        product_description="homemade fermented achaar + herbal immunity powder mix",
    )
    ev = engine.evaluate(facts, ocr_blockers=ocr["blocker_messages"])
    pack = build_decision_pack("s5", facts, ev, ocr_report=ocr)

    assert pack["status"] == "ESCALATION_REQUIRED"
    assert pack["mock_application_draft"] is None
    assert pack["officer_escalation_memo"] is not None
    assert len(pack["officer_escalation_memo"]["reasons"]) >= 2
