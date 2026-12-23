"""40 deterministic unit tests for KhaadyaSetu April 1, 2026 FSSAI policy engine."""
import pytest
from src.policy_engine import BusinessFacts, PathwayTier, PolicyEngine, RequirementStatus

engine = PolicyEngine()


@pytest.mark.parametrize("turnover", [0, 100_000, 1_200_000, 1_200_001, 2_500_000, 4_000_000, 10_000_000, 14_999_999, 15_000_000])
def test_basic_registration_threshold_up_to_1_5_cr(turnover):
    res = engine.evaluate(BusinessFacts(kob="RETAILER", state="Rajasthan", annual_turnover_inr=turnover))
    assert res.pathway == PathwayTier.BASIC_REGISTRATION
    assert res.form == "Form A"
    assert res.annual_fee_inr == 100
    assert res.validity_model == "perpetual"


@pytest.mark.parametrize("turnover", [15_000_001, 20_000_000, 50_000_000, 150_000_000, 200_000_000, 350_000_000, 499_999_999, 500_000_000])
def test_state_license_threshold_1_5_to_50_cr(turnover):
    res = engine.evaluate(BusinessFacts(kob="RETAILER", state="Maharashtra", annual_turnover_inr=turnover))
    assert res.pathway == PathwayTier.STATE_LICENSE
    assert res.form == "Form B"
    assert 2000 <= res.annual_fee_inr <= 5000


@pytest.mark.parametrize("turnover", [500_000_001, 750_000_000, 1_000_000_000, 5_000_000_000])
def test_central_license_above_50_cr(turnover):
    res = engine.evaluate(BusinessFacts(kob="RETAILER", state="Delhi", annual_turnover_inr=turnover))
    assert res.pathway == PathwayTier.CENTRAL_LICENSE
    assert res.form == "Form B"
    assert res.annual_fee_inr == 7500


@pytest.mark.parametrize("flag", ["is_ecommerce", "is_importer", "is_exporter", "is_multi_state"])
def test_central_mandatory_triggers_override_low_turnover(flag):
    res = engine.evaluate(BusinessFacts(kob="RETAILER", state="Rajasthan", annual_turnover_inr=500_000, **{flag: True}))
    assert res.pathway == PathwayTier.CENTRAL_LICENSE
    assert res.annual_fee_inr == 7500
    assert res.primary_rule_id.startswith("FSSAI-2026-CENT-")


@pytest.mark.parametrize("kob", ["RETAILER", "WHOLESALER", "DISTRIBUTOR", "TRANSPORTER", "STORAGE"])
def test_tatkal_eligible_kobs(kob):
    res = engine.evaluate(BusinessFacts(kob=kob, state="Delhi", annual_turnover_inr=5_000_000, requested_tatkal=True))
    assert res.tatkal.status == RequirementStatus.APPLICABLE


@pytest.mark.parametrize("kob", ["MANUFACTURER", "PROCESSOR", "REPACKER", "CLOUD_KITCHEN", "RESTAURANT", "CATERER"])
def test_tatkal_ineligible_kobs(kob):
    res = engine.evaluate(BusinessFacts(kob=kob, state="Delhi", annual_turnover_inr=5_000_000, requested_tatkal=True))
    assert res.tatkal.status == RequirementStatus.INAPPLICABLE


@pytest.mark.parametrize("query", ["How do I file GST?", "Need a mudra loan", "Help with income tax ITR", "Social media marketing"])
def test_out_of_scope_refusal(query):
    assert engine.is_out_of_scope(query) is True
