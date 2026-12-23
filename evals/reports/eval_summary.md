# KhaadyaSetu Evaluation Report (EY Techathon 7.0 · PS 3)

| Metric | Target | KhaadyaSetu (Neuro-Symbolic) | Vanilla LLM RAG Baseline (Pre-2026) |
| :--- | :---: | :---: | :---: |
| **Pathway Accuracy / F1** (50 Hinglish journeys) | ≥ 98% | **100.0%** | 32.0% |
| **Adversarial & Edge Defense** (20 cases) | ≥ 95% | **100.0%** | N/A (unguarded) |
| **Cross-Doc Mismatch Recall** (20 pairs) | ≥ 95% | **100.0%** | N/A (no OCR shield) |
| **Citation Faithfulness** (Official Apr 2026) | 100% | **100.0%** | Outdated ₹12L/₹20Cr |
| **Est. Cost / 6-Min MSME Session** | ~₹5.10 | **₹5.10** | ₹1,000–₹3,000 (consultant) |
| **Target Voice Turn Latency** | 1.25–1.80s | **~1.25–1.80s** | — |

## Failure & Limitation Disclosure
- Total deterministic failures logged: **0** (see `evals/reports/failure_log.json`).
- **Known limitation:** Live noisy-audio WER depends on real Sarvam Saaras API audio streams; local offline runs use deterministic mock transcripts with simulated noise flags.
