# KhaadyaSetu (खाद्यसेतु)
**EY Techathon 7.0 · Problem Statement 3 — Challenge III: AI for Every Business**

A **neuro-symbolic, voice-first Hinglish Government Interface Navigator** guiding Indian MSMEs through **FSSAI Registration & Licensing (FoSCoS)** — anchored on the **April 1, 2026 FSSAI regulatory reform**.

## Round 1 Submission Deliverables
- `docs/KhaadyaSetu_PS3_Idea_Deck.pptx` — 12-slide executive idea deck
- `docs/KhaadyaSetu_PS3_Proposal_Summary.pdf` — 4-page market-backed proposal summary

## Core Architecture
- **Strict Separation of Concerns:** The LLM/speech layer only extracts structured JSON facts and explains outcomes in plain Hinglish. All eligibility, fee tiers, Tatkal checks, and citations are owned by the **pure-Python Deterministic Policy Engine** (`policy/fssai_rules_2026_04.yaml`).
- **4-State Classifier:** `APPLICABLE`, `CONDITIONAL`, `INAPPLICABLE`, `UNRESOLVED`.
- **Anti-Reversion Shield:** Cross-document OCR & fuzzy mismatch detector (PAN, Electricity Bill, Rent Deed, Udyam) flagging the 30-day FoSCoS auto-rejection trap before filing.
- **Live Pathway-Flip Engine:** Re-evaluates immediately when spoken business facts change (e.g., adding Amazon/Swiggy flips `BASIC_REGISTRATION` → `CENTRAL_LICENSE`).
- **PII Masking & Audit Trail:** Automatically masks PAN/Aadhaar before logging to append-only JSONL.

## April 1, 2026 FSSAI Thresholds Encoded
| Tier | Form | Annual Turnover | Fee / Yr | Validity |
| :--- | :--- | :--- | :--- | :--- |
| **Basic Registration** | Form A | Up to ₹1.5 Crore | ₹100 | Perpetual |
| **State License** | Form B | >₹1.5 Cr to ₹50 Cr | ₹2,000–₹5,000 | Perpetual |
| **Central License** | Form B | >₹50 Cr (or E-comm / Import / Export / Multi-state) | ₹7,500 | Perpetual |

## Quickstart
```bash
pip install -r requirements.txt
pytest -v
python evals/run_evals.py
uvicorn src.api.main:app --reload
```
Open `http://127.0.0.1:8000` for the mobile-first dark-mode Web Mic UI.

## Strict Non-Goals
- No live FoSCoS API submissions or payments
- No regulatory approval or compliance certification claims
- No general MSME chat (refuses GST, ITR, loans, marketing)
- No guessing on ambiguous/hybrid food products (marked `UNRESOLVED` → Escalation Memo)
