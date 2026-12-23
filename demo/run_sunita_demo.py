"""
End-to-end terminal demo replaying all 5 mandatory EY Techathon 7.0 PS 3 scenarios
for persona: Sunita Sharma ("Maa Ki Rasoi Pickles & Spices", Jaipur, ₹40L turnover).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.exporters.escalation_memo import build_escalation_memo_json
from src.exporters.mock_forms import build_mock_form_json
from src.graph.pipeline import KhaadyaSetuGraph, KhaadyaSetuState
from src.ocr.extractor import ExtractedDocument
from src.ocr.mismatch_shield import MismatchShield
from src.policy_engine import BusinessFacts, PolicyEngine


def main() -> None:
    graph = KhaadyaSetuGraph(audit_log_path=str(ROOT / "logs" / "demo_audit.jsonl"))
    engine = PolicyEngine()
    shield = MismatchShield()

    print("\n=== KhaadyaSetu (खाद्यसेतु) — 5 Mandatory PS 3 Scenarios ===\n")

    # Scenario 1: Initial Basic -> Live Fact Change Flips to Central
    s1 = graph.run(KhaadyaSetuState(
        session_id="sunita-demo", turn_id=1,
        raw_input="Mera achaar business hai Jaipur mein, saal ka 40 lakh turnover hai.",
    ))
    print(f"[1a] Initial Pathway: {s1.policy_verdict.pathway.value} ({s1.policy_verdict.form}, {s1.policy_verdict.fee_range_inr})")

    s2 = graph.run(KhaadyaSetuState(
        session_id="sunita-demo", turn_id=2,
        raw_input="Ab hum Amazon aur Swiggy pe bhi sell karne ki soch rahe hain.",
        facts=s1.facts, previous_verdict=s1.policy_verdict,
    ))
    print(f"[1b] Fact Change Flip: {s2.pathway_flip_diff.summary}")

    # Scenario 2: Missing Rent Agreement / NABL Water Test blocks Mock Form
    mock = build_mock_form_json("sunita-demo", s2.facts, s2.policy_verdict)
    print(f"[2] Missing Docs Gate: finalized={mock['finalized']}, status={mock['status']}, blockers={len(mock['blockers'])}")

    # Scenario 3: Hybrid / Ambiguous Food Product -> UNRESOLVED
    s3 = graph.run(KhaadyaSetuState(
        session_id="sunita-demo", turn_id=3,
        raw_input="Mera homemade fermented achaar + herbal immunity powder mix hai, Jaipur mein 40 lakh turnover.",
    ))
    print(f"[3] Hybrid Ambiguity: pathway={s3.policy_verdict.pathway.value}, confidence={s3.policy_verdict.confidence}")

    # Scenario 4: Tatkal requested for manufacturing -> INAPPLICABLE
    s4 = graph.run(KhaadyaSetuState(
        session_id="sunita-demo", turn_id=4,
        raw_input="Mera achaar factory hai Jaipur mein, 2 crore turnover hai. Kya Tatkal license mil sakta hai?",
    ))
    print(f"[4] Tatkal Trap: tatkal={s4.policy_verdict.tatkal.status.value}, pathway={s4.policy_verdict.pathway.value}")

    # Scenario 5: Name Mismatch + Hybrid Product -> Escalation Memo
    rep = shield.check([
        ExtractedDocument(doc_type="PAN", proprietor_name="Sunita Sharma", pincode="302021"),
        ExtractedDocument(doc_type="UDYAM", proprietor_name="Sunita Devi", pincode="302021"),
    ])
    facts5 = BusinessFacts(
        business_name="Maa Ki Rasoi Pickles & Spices", owner_name="Sunita Sharma",
        state="Rajasthan", kob="MANUFACTURER", annual_turnover_inr=4_000_000,
        product_description="fermented achaar + herbal immunity powder",
    )
    ev5 = engine.evaluate(facts5, ocr_blockers=rep.blocker_messages)
    memo = build_escalation_memo_json("sunita-demo", facts5, ev5, rep)
    print(f"[5] Escalation Memo: status={memo['pathway_status']}, mismatches={len(memo['mismatch_evidence'])}, questions={len(memo['clarification_questions'])}")
    print("\nAll 5 mandatory PS 3 scenarios completed with ZERO uncaught exceptions.\n")


if __name__ == "__main__":
    main()
