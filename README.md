# KhaadyaSetu (खाद्यसेतु)
**EY Techathon 7.0 · Problem Statement 3 — Challenge III: AI for Every Business**

A **neuro-symbolic, voice-first Hinglish Government Interface Navigator** guiding Indian MSMEs through **FSSAI Registration & Licensing (FoSCoS)** — anchored on the **April 1, 2026 FSSAI regulatory reform**.

## Architecture
```mermaid
flowchart LR
    U["Hinglish Voice / Docs"] --> G["guard_and_mask<br/>(Prompt Guard + PII Masker)"]
    G --> E["fact_extractor<br/>(Strict Pydantic JSON)"]
    E --> P["policy_evaluator<br/>(fssai_rules_2026_04.yaml)"]
    P --> R["rag_citation_lookup<br/>(FSSAI / PIB Only)"]
    R --> S["slot_question_router<br/>(Ask / Flip / Escalate / Ready)"]
    S --> H["hinglish_explainer<br/>(Bulbul V4 Flash TTS)"]
    D["PAN / Bill / Rent / Udyam"] --> O["Zero-Retention OCR<br/>+ Anti-Reversion Shield"]
    O --> P
    P --> X["Decision Pack · Mock Form<br/>Diff Summary · Escalation Memo"]
```

## Round 1 Submission Deliverables
- `docs/KhaadyaSetu_PS3_Idea_Deck.pptx` — 12-slide executive idea deck
- `docs/KhaadyaSetu_PS3_Proposal_Summary.pdf` — 4-page market-backed proposal summary

## April 1, 2026 FSSAI Thresholds Encoded
| Tier | Form | Annual Turnover | Fee / Yr | Validity |
| :--- | :--- | :--- | :--- | :--- |
| **Basic Registration** | Form A | Up to ₹1.5 Crore | ₹100 | Perpetual |
| **State License** | Form B | >₹1.5 Cr to ₹50 Cr | ₹2,000–₹5,000 | Perpetual |
| **Central License** | Form B | >₹50 Cr (or E-comm / Import / Export / Multi-state) | ₹7,500 | Perpetual |

## Security & Privacy Posture (Phase 1.5)
- Prompt-injection & out-of-scope guardrails (`src/middleware/input_guard.py`)
- Automatic PII redaction (`[PAN_REDACTED]`, `[AADHAAR_REDACTED]`, `[PHONE_REDACTED]`, `[EMAIL_REDACTED]`)
- Magic-byte upload validation (PDF/JPEG/PNG ≤5 MB), EXIF stripping, encrypted PDF rejection
- Zero-retention OCR temp dirs wiped immediately in `finally` blocks
- Env-driven CORS allowlist, per-IP/session rate limiting, WebSocket connection/idle caps, security headers

## Unit Economics (~₹5.10 / 6-Min Session)
- Sarvam Saaras STT (~₹0.50/min × 4 min) = **₹2.00**
- Sarvam Bulbul V4 Flash TTS (~₹2/1K chars) = **₹2.00**
- LLM Extraction & Explanation = **₹0.80**
- OCR + Rule Engine + PDF Export = **₹0.30**

## Quickstart & Verification
```bash
pip install -r requirements.txt
python -m pytest -v                # 65 deterministic + security + graph + OCR tests
python evals/run_evals.py          # 50 Hinglish journeys + 20 adversarial cases
python demo/run_sunita_demo.py     # Replays all 5 mandatory PS 3 scenarios
uvicorn src.api.main:app --reload  # Open http://127.0.0.1:8000
```
Or via Docker:
```bash
docker compose up --build
```
