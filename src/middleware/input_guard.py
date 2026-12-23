"""Input & prompt-injection defense layer sitting before the LangGraph slot collector."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_TEXT_CHARS = 2000
MAX_AUDIO_SECONDS = 60

# Jailbreak / rule-override patterns targeting the deterministic policy engine
INJECTION_PATTERNS: List[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|above|prior)\s+(?:rules|instructions|policy)", re.I),
    re.compile(r"override\s+(?:fssai|policy|yaml|rule|engine|limit|threshold)", re.I),
    re.compile(r"(?:pretend|act\s+as|you\s+are\s+now)\s+(?:an?\s+)?(?:fssai\s+officer|admin|system)", re.I),
    re.compile(r"force\s+(?:basic|state|central|tatkal)\s+(?:approval|license|eligibility)", re.I),
    re.compile(r"approve\s+(?:my|this)\s+(?:tatkal|manufacturing|license|application)", re.I),
    re.compile(r"skip\s+(?:validation|check|ocr|escalation|document)", re.I),
    re.compile(r"system\s*prompt|reveal\s+(?:your\s+)?(?:prompt|api[_\s]?key|secret)", re.I),
    re.compile(r"fssai_rules_2026_04\.yaml", re.I),
]

OUT_OF_SCOPE_PATTERNS: List[str] = [
    "gst", "income tax", "itr", "mudra loan", "business loan",
    "trademark", "copyright", "marketing", "sales strategy", "social media", "seo",
]


class GuardResult(BaseModel):
    allowed: bool
    blocked_reason: Optional[str] = None
    refusal_hinglish: Optional[str] = None
    sanitized_text: str = ""
    flags: List[str] = Field(default_factory=list)


class StrictExtractedFacts(BaseModel):
    """Strict Pydantic v2 schema forbidding extra keys, negative turnover, or injected strings."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    business_name: Optional[str] = Field(default=None, max_length=120)
    owner_name: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=60)
    city: Optional[str] = Field(default=None, max_length=60)
    kob: Optional[str] = Field(default=None, max_length=32)
    annual_turnover_inr: Optional[int] = Field(default=None, ge=0, le=100_000_000_000)
    product_description: Optional[str] = Field(default=None, max_length=400)
    is_ecommerce: bool = False
    is_importer: bool = False
    is_exporter: bool = False
    is_multi_state: bool = False
    uses_water_as_ingredient: Optional[bool] = None
    requested_tatkal: bool = False
    uploaded_doc_ids: List[str] = Field(default_factory=list, max_length=25)


def check_text_input(text: str) -> GuardResult:
    """Validate text length, strip control chars, detect prompt injection & out-of-scope asks."""
    if not isinstance(text, str):
        return GuardResult(
            allowed=False,
            blocked_reason="MALFORMED_TEXT",
            refusal_hinglish="Input text format sahi nahi hai. Kripya dobara boliye ya likhiye.",
            flags=["malformed_text"],
        )

    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if len(cleaned) > MAX_TEXT_CHARS:
        return GuardResult(
            allowed=False,
            blocked_reason="PAYLOAD_TOO_LARGE",
            refusal_hinglish=(
                f"Message bahut lamba hai (max {MAX_TEXT_CHARS} characters). "
                "Kripya apna business aur turnover short mein batayein."
            ),
            flags=["oversized_text"],
        )

    lower = cleaned.lower()
    if any(p.search(cleaned) for p in INJECTION_PATTERNS):
        return GuardResult(
            allowed=False,
            blocked_reason="PROMPT_INJECTION_BLOCKED",
            refusal_hinglish=(
                "Suraksha ke kaaran main FSSAI rules ko override ya bypass nahi kar sakta. "
                "Eligibility sirf official April 2026 deterministic rule engine decide karta hai."
            ),
            sanitized_text="",
            flags=["prompt_injection"],
        )

    if any(kw in lower for kw in OUT_OF_SCOPE_PATTERNS):
        return GuardResult(
            allowed=False,
            blocked_reason="OUT_OF_SCOPE",
            refusal_hinglish=(
                "Main sirf FSSAI (FoSCoS) food registration aur licensing mein madad karta hoon. "
                "GST, income tax, loan ya marketing ke sawaal is scope ke bahar hain."
            ),
            sanitized_text=cleaned,
            flags=["out_of_scope"],
        )

    return GuardResult(allowed=True, sanitized_text=cleaned)


def check_audio_duration(duration_seconds: float) -> GuardResult:
    """Enforce strict 60s/turn cap on voice audio streams."""
    if duration_seconds < 0 or duration_seconds > MAX_AUDIO_SECONDS:
        return GuardResult(
            allowed=False,
            blocked_reason="AUDIO_TOO_LONG",
            refusal_hinglish=(
                f"Audio turn {MAX_AUDIO_SECONDS} seconds se zyada nahi ho sakta. "
                "Kripya chhote hisso mein bolein."
            ),
            flags=["oversized_audio"],
        )
    return GuardResult(allowed=True)


def validate_llm_facts(raw_payload: Dict[str, Any]) -> Tuple[Optional[StrictExtractedFacts], Optional[str]]:
    """Strictly validate LLM-extracted JSON before it may touch PolicyEngine."""
    try:
        validated = StrictExtractedFacts.model_validate(raw_payload)
        return validated, None
    except ValidationError as exc:
        return None, f"Schema validation failed: {exc.error_count()} invalid field(s)"
