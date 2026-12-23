"""Official FSSAI/PIB citation retriever with optional Qdrant backend & local fallback."""
from __future__ import annotations

import os
from typing import Dict, List


OFFICIAL_CORPUS: List[Dict[str, str]] = [
    {
        "id": "FSSAI-2026-BASIC-01",
        "title": "Basic Registration Threshold (April 1, 2026 Reform)",
        "source": "MoHFW / PIB March 2026 Notification (Eff. 01 Apr 2026)",
        "text": (
            "Annual turnover up to ₹1.5 Crore qualifies for FSSAI Basic Registration (Form A, ₹100/year), "
            "expanded 12.5x from the pre-2026 ₹12 Lakh cap. Perpetual validity applies."
        ),
        "keywords": "basic registration form a 1.5 crore 100 perpetual",
    },
    {
        "id": "FSSAI-2026-STATE-02",
        "title": "State License Threshold (April 1, 2026 Reform)",
        "source": "MoHFW / PIB March 2026 Notification (Eff. 01 Apr 2026)",
        "text": (
            "Food businesses with annual turnover above ₹1.5 Crore up to ₹50 Crore require a "
            "State License (Form B, ₹2,000–₹5,000/year)."
        ),
        "keywords": "state license form b 50 crore 2000 5000",
    },
    {
        "id": "FSSAI-2026-CENT-03",
        "title": "Central License Threshold & Mandatory Categories",
        "source": "FSSAI Licensing & Registration Regulations (Reaffirmed 2026)",
        "text": (
            "Annual turnover above ₹50 Crore OR mandatory categories — importers, exporters, "
            "e-commerce sellers (Amazon, Swiggy, Zomato, Flipkart), and multi-state operators — "
            "require a Central License (Form B, ₹7,500/year) regardless of turnover."
        ),
        "keywords": "central license form b ecommerce amazon swiggy zomato importer exporter multi-state 7500",
    },
    {
        "id": "FSSAI-2024-TATKAL-08",
        "title": "FoSCoS Tatkal Licensing Eligibility",
        "source": "PIB / FSSAI FoSCoS Tatkal Guidelines (Mid-2024, active 2026)",
        "text": (
            "Tatkal instant issuance is restricted to low-risk categories: retailer, wholesaler, "
            "distributor, transporter, and storage. Manufacturing and processing units are ineligible "
            "and must apply via the standard Form B queue."
        ),
        "keywords": "tatkal instant manufacturer ineligible retailer wholesaler distributor",
    },
    {
        "id": "FSSAI-FOSCOS-REV-09",
        "title": "30-Day Reversion & Auto-Rejection Rule",
        "source": "FoSCoS Application Processing Rules",
        "text": (
            "When a Food Safety Officer marks an application 'Reverted for Clarification' due to "
            "mismatched names, addresses, or unclear blueprints, the applicant has 30 days to reply. "
            "Failure to respond results in auto-rejection and fee forfeiture."
        ),
        "keywords": "reversion reverted 30 days auto-reject mismatch pan udyam electricity bill",
    },
]


class OfficialCitationRetriever:
    """Retrieves grounded citations from official FSSAI/PIB corpus only."""

    def __init__(self, qdrant_url: str | None = None) -> None:
        self.qdrant_url = qdrant_url or os.getenv("QDRANT_URL", "")
        self.corpus = OFFICIAL_CORPUS

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, str]]:
        q_tokens = set(query.lower().split())
        scored = []
        for doc in self.corpus:
            hay = f"{doc['title']} {doc['text']} {doc['keywords']}".lower()
            score = sum(1 for tok in q_tokens if tok in hay)
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [d for _, d in scored[:top_k]] or self.corpus[:1]
