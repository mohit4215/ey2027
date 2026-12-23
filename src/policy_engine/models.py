"""Typed Pydantic v2 models for KhaadyaSetu deterministic policy evaluation."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PathwayTier(str, Enum):
    BASIC_REGISTRATION = "BASIC_REGISTRATION"
    STATE_LICENSE = "STATE_LICENSE"
    CENTRAL_LICENSE = "CENTRAL_LICENSE"
    UNRESOLVED = "UNRESOLVED"


class RequirementStatus(str, Enum):
    APPLICABLE = "APPLICABLE"
    CONDITIONAL = "CONDITIONAL"
    INAPPLICABLE = "INAPPLICABLE"
    UNRESOLVED = "UNRESOLVED"


class DocUploadStatus(str, Enum):
    VERIFIED = "VERIFIED"
    PENDING = "PENDING"
    MISMATCH = "MISMATCH"
    NOT_REQUIRED = "NOT_REQUIRED"


class BusinessFacts(BaseModel):
    """Structured facts extracted from Hinglish speech / docs (LLM output)."""
    business_name: Optional[str] = None
    owner_name: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    kob: Optional[str] = Field(
        default=None,
        description="Kind of Business key from kob_matrix.yaml (e.g., MANUFACTURER, RETAILER)."
    )
    annual_turnover_inr: Optional[int] = Field(
        default=None, ge=0, description="Projected or actual annual turnover in INR."
    )
    product_description: Optional[str] = None
    is_ecommerce: bool = False
    is_importer: bool = False
    is_exporter: bool = False
    is_multi_state: bool = False
    uses_water_as_ingredient: Optional[bool] = None
    requested_tatkal: bool = False
    uploaded_doc_ids: List[str] = Field(default_factory=list)


class RequirementItem(BaseModel):
    id: str
    name: str
    status: RequirementStatus
    doc_status: DocUploadStatus = DocUploadStatus.PENDING
    format: Optional[str] = None
    authority: Optional[str] = None
    reason: str
    rule_id: str
    citation: str


class TatkalDecision(BaseModel):
    requested: bool
    status: RequirementStatus
    reason: str
    rule_id: str
    citation: str


class EvaluationResult(BaseModel):
    policy_version: str
    effective_date: str
    pathway: PathwayTier
    form: Optional[str] = None
    annual_fee_inr: Optional[int] = None
    fee_range_inr: Optional[str] = None
    validity_model: str = "perpetual"
    annual_compliance_note: str
    primary_rule_id: str
    primary_citation: str
    confidence: float = Field(ge=0.0, le=1.0)
    ready_for_mock_filing: bool
    escalation_required: bool
    escalation_reasons: List[str] = Field(default_factory=list)
    missing_facts: List[str] = Field(default_factory=list)
    missing_documents: List[str] = Field(default_factory=list)
    tatkal: TatkalDecision
    requirements: List[RequirementItem] = Field(default_factory=list)
    advisory_disclaimer: str = (
        "ADVISORY READINESS ONLY: KhaadyaSetu does NOT submit applications to FoSCoS, "
        "issue approvals, or certify regulatory compliance."
    )


class PathwayDiff(BaseModel):
    previous_pathway: PathwayTier
    new_pathway: PathwayTier
    pathway_changed: bool
    fee_delta_inr: int
    added_documents: List[str] = Field(default_factory=list)
    removed_documents: List[str] = Field(default_factory=list)
    changed_facts: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    summary: str
