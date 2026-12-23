"""Pure-Python deterministic FSSAI policy engine (April 1, 2026 rules)."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional
import yaml

from src.policy_engine.models import (
    BusinessFacts,
    DocUploadStatus,
    EvaluationResult,
    PathwayDiff,
    PathwayTier,
    RequirementItem,
    RequirementStatus,
    TatkalDecision,
)

DEFAULT_POLICY_DIR = Path(__file__).resolve().parents[2] / "policy"


class PolicyEngine:
    """Deterministic evaluator for FSSAI Form A / Form B / Tatkal pathways."""

    def __init__(self, policy_dir: Optional[Path] = None) -> None:
        pdir = Path(policy_dir) if policy_dir else DEFAULT_POLICY_DIR
        self.rules = yaml.safe_load((pdir / "fssai_rules_2026_04.yaml").read_text(encoding="utf-8"))
        self.kob_matrix = yaml.safe_load((pdir / "kob_matrix.yaml").read_text(encoding="utf-8"))

    def is_out_of_scope(self, text: str) -> bool:
        """Detect non-FSSAI general MSME queries that must be politely refused."""
        lower = text.lower()
        return any(kw in lower for kw in self.rules.get("out_of_scope_keywords", []))

    def _detect_hybrid_ambiguity(self, product_description: Optional[str]) -> List[str]:
        if not product_description:
            return []
        lower = product_description.lower()
        return [
            kw for kw in self.kob_matrix.get("hybrid_ambiguity_keywords", [])
            if kw in lower
        ]

    def _missing_facts(self, facts: BusinessFacts) -> List[str]:
        missing: List[str] = []
        if not facts.kob:
            missing.append("kob")
        if facts.annual_turnover_inr is None:
            missing.append("annual_turnover_inr")
        if not facts.state:
            missing.append("state")
        if facts.kob and facts.kob.upper() in ("MANUFACTURER", "PROCESSOR", "REPACKER"):
            if facts.uses_water_as_ingredient is None:
                missing.append("uses_water_as_ingredient")
        return missing

    def _evaluate_tatkal(self, facts: BusinessFacts) -> TatkalDecision:
        tatkal_cfg = self.rules["tatkal"]
        kob_key = (facts.kob or "").upper()
        if not kob_key:
            return TatkalDecision(
                requested=facts.requested_tatkal,
                status=RequirementStatus.CONDITIONAL,
                reason="Kind of Business (KoB) must be confirmed before checking Tatkal eligibility.",
                rule_id=tatkal_cfg["rule_id"],
                citation=tatkal_cfg["citation"],
            )
        if kob_key in tatkal_cfg["eligible_kobs"]:
            return TatkalDecision(
                requested=facts.requested_tatkal,
                status=RequirementStatus.APPLICABLE,
                reason=f"{kob_key} is eligible for FoSCoS Tatkal instant issuance (subject to zero mismatch).",
                rule_id=tatkal_cfg["rule_id"],
                citation=tatkal_cfg["citation"],
            )
        return TatkalDecision(
            requested=facts.requested_tatkal,
            status=RequirementStatus.INAPPLICABLE,
            reason=(
                f"Tatkal is restricted to low-risk retail, wholesale, distributor, transport, and storage. "
                f"{kob_key} is ineligible and must use the standard licensing queue."
            ),
            rule_id=tatkal_cfg["rule_id"],
            citation=tatkal_cfg["citation"],
        )

    def _build_requirements(
        self, pathway: PathwayTier, facts: BusinessFacts
    ) -> List[RequirementItem]:
        if pathway == PathwayTier.UNRESOLVED:
            return []
        doc_cfg = self.kob_matrix["document_requirements"][pathway.value]
        kob_key = (facts.kob or "").upper()
        kob_info = self.kob_matrix["kind_of_business"].get(kob_key, {})
        uploaded = set(facts.uploaded_doc_ids)
        items: List[RequirementItem] = []

        for d in doc_cfg.get("mandatory", []):
            d_status = DocUploadStatus.VERIFIED if d["id"] in uploaded else DocUploadStatus.PENDING
            items.append(
                RequirementItem(
                    id=d["id"],
                    name=d["name"],
                    status=RequirementStatus.APPLICABLE,
                    doc_status=d_status,
                    format=d.get("format"),
                    authority=d.get("authority"),
                    reason=f"Mandatory for {pathway.value}.",
                    rule_id=f"DOC-{pathway.value}-{d['id']}",
                    citation=d.get("citation", "FoSCoS Checklist"),
                )
            )

        for d in doc_cfg.get("conditional", []):
            trigger = d["trigger"]
            status = RequirementStatus.INAPPLICABLE
            reason = f"Not triggered for current business profile ({trigger}=False)."
            doc_status = DocUploadStatus.NOT_REQUIRED

            if trigger == "is_manufacturing":
                if kob_info.get("is_manufacturing", False):
                    status = RequirementStatus.APPLICABLE
                    reason = "Triggered because Kind of Business is a manufacturing/processing unit."
                    doc_status = DocUploadStatus.VERIFIED if d["id"] in uploaded else DocUploadStatus.PENDING
            elif trigger == "uses_water_as_ingredient":
                if facts.uses_water_as_ingredient is True:
                    status = RequirementStatus.APPLICABLE
                    reason = "Triggered because water is used as an ingredient in production."
                    doc_status = DocUploadStatus.VERIFIED if d["id"] in uploaded else DocUploadStatus.PENDING
                elif facts.uses_water_as_ingredient is None:
                    status = RequirementStatus.CONDITIONAL
                    reason = "Pending user confirmation: is water used as an ingredient?"
                    doc_status = DocUploadStatus.PENDING
            elif trigger == "is_import_or_export":
                if facts.is_importer or facts.is_exporter:
                    status = RequirementStatus.APPLICABLE
                    reason = "Triggered because business conducts import or export operations."
                    doc_status = DocUploadStatus.VERIFIED if d["id"] in uploaded else DocUploadStatus.PENDING
            elif trigger == "is_transporter":
                if kob_key == "TRANSPORTER":
                    status = RequirementStatus.APPLICABLE
                    reason = "Triggered because Kind of Business is TRANSPORTER."
                    doc_status = DocUploadStatus.VERIFIED if d["id"] in uploaded else DocUploadStatus.PENDING

            items.append(
                RequirementItem(
                    id=d["id"],
                    name=d["name"],
                    status=status,
                    doc_status=doc_status,
                    format=d.get("format"),
                    authority=d.get("authority"),
                    reason=reason,
                    rule_id=f"DOC-{pathway.value}-{d['id']}",
                    citation=d.get("citation", "FoSCoS Checklist"),
                )
            )
        return items

    def evaluate(
        self,
        facts: BusinessFacts,
        ocr_blockers: Optional[List[str]] = None,
    ) -> EvaluationResult:
        """Deterministically evaluate FSSAI pathway, requirements, and escalation status."""
        ocr_blockers = ocr_blockers or []
        thresholds = self.rules["thresholds"]
        fees = self.rules["fees_inr_per_year"]
        missing_facts = self._missing_facts(facts)
        escalation_reasons: List[str] = []

        # 1. Check hybrid / ambiguous product category FIRST
        hybrid_hits = self._detect_hybrid_ambiguity(facts.product_description)
        if hybrid_hits:
            escalation_reasons.append(
                f"Ambiguous hybrid/proprietary product keywords detected ({', '.join(hybrid_hits)}). "
                "Cannot assign standard FoSCoS KoB product code — requires official FSSAI clarification."
            )

        # 2. Check cross-document OCR blockers
        if ocr_blockers:
            escalation_reasons.extend(ocr_blockers)

        # 3. Evaluate Tatkal deterministically
        tatkal = self._evaluate_tatkal(facts)

        # 4. Determine Pathway (Mandatory Central triggers override turnover)
        pathway = PathwayTier.UNRESOLVED
        primary_rule_id = "FSSAI-2026-UNRES-00"
        primary_citation = "Official FSSAI clarification required before pathway assignment."

        if hybrid_hits:
            pathway = PathwayTier.UNRESOLVED
        else:
            central_trigger = None
            for trig in self.rules["central_mandatory_triggers"]:
                if getattr(facts, trig["field"], False):
                    central_trigger = trig
                    break

            if central_trigger is not None:
                pathway = PathwayTier.CENTRAL_LICENSE
                primary_rule_id = central_trigger["rule_id"]
                primary_citation = central_trigger["citation"]
            elif facts.annual_turnover_inr is not None:
                t = facts.annual_turnover_inr
                if t <= thresholds["basic_max_turnover_inr"]:
                    pathway = PathwayTier.BASIC_REGISTRATION
                    primary_rule_id = fees["BASIC_REGISTRATION"]["rule_id"]
                    primary_citation = fees["BASIC_REGISTRATION"]["citation"]
                elif t <= thresholds["state_max_turnover_inr"]:
                    pathway = PathwayTier.STATE_LICENSE
                    primary_rule_id = fees["STATE_LICENSE"]["rule_id"]
                    primary_citation = fees["STATE_LICENSE"]["citation"]
                else:
                    pathway = PathwayTier.CENTRAL_LICENSE
                    primary_rule_id = fees["CENTRAL_LICENSE"]["rule_id"]
                    primary_citation = fees["CENTRAL_LICENSE"]["citation"]

        # 5. Build requirements & missing doc list
        requirements = self._build_requirements(pathway, facts)
        missing_docs = [
            r.name for r in requirements
            if r.status == RequirementStatus.APPLICABLE and r.doc_status == DocUploadStatus.PENDING
        ]

        # 6. Fee metadata
        form = None
        annual_fee = None
        fee_range = None
        if pathway != PathwayTier.UNRESOLVED:
            fcfg = fees[pathway.value]
            form = fcfg["form"]
            annual_fee = fcfg["default_fee"]
            if fcfg["min_fee"] == fcfg["max_fee"]:
                fee_range = f"₹{fcfg['default_fee']:,}/yr"
            else:
                fee_range = f"₹{fcfg['min_fee']:,}–₹{fcfg['max_fee']:,}/yr"

        # 7. Confidence & readiness gate
        escalation_required = len(escalation_reasons) > 0
        confidence = 0.98
        if missing_facts:
            confidence -= 0.12 * len(missing_facts)
        if hybrid_hits:
            confidence = min(confidence, 0.42)
        if ocr_blockers:
            confidence -= 0.22 * len(ocr_blockers)
        confidence = round(max(0.15, min(0.99, confidence)), 2)

        ready_for_mock_filing = (
            pathway != PathwayTier.UNRESOLVED
            and not missing_facts
            and not missing_docs
            and not escalation_required
        )

        return EvaluationResult(
            policy_version=self.rules["version"],
            effective_date=self.rules["effective_date"],
            pathway=pathway,
            form=form,
            annual_fee_inr=annual_fee,
            fee_range_inr=fee_range,
            validity_model=self.rules["validity_model"],
            annual_compliance_note=self.rules["annual_compliance_note"],
            primary_rule_id=primary_rule_id,
            primary_citation=primary_citation,
            confidence=confidence,
            ready_for_mock_filing=ready_for_mock_filing,
            escalation_required=escalation_required,
            escalation_reasons=escalation_reasons,
            missing_facts=missing_facts,
            missing_documents=missing_docs,
            tatkal=tatkal,
            requirements=requirements,
        )

    def diff_evaluations(
        self,
        old_facts: BusinessFacts,
        new_facts: BusinessFacts,
        old_eval: Optional[EvaluationResult] = None,
        new_eval: Optional[EvaluationResult] = None,
    ) -> PathwayDiff:
        """Compute live pathway-flip diff when business facts change mid-conversation."""
        old_e = old_eval or self.evaluate(old_facts)
        new_e = new_eval or self.evaluate(new_facts)

        old_docs = {r.id: r.name for r in old_e.requirements if r.status == RequirementStatus.APPLICABLE}
        new_docs = {r.id: r.name for r in new_e.requirements if r.status == RequirementStatus.APPLICABLE}

        added = [new_docs[k] for k in sorted(set(new_docs) - set(old_docs))]
        removed = [old_docs[k] for k in sorted(set(old_docs) - set(new_docs))]

        changed_facts: Dict[str, Dict[str, object]] = {}
        old_d = old_facts.model_dump()
        new_d = new_facts.model_dump()
        for k in old_d:
            if old_d[k] != new_d[k]:
                changed_facts[k] = {"from": old_d[k], "to": new_d[k]}

        fee_old = old_e.annual_fee_inr or 0
        fee_new = new_e.annual_fee_inr or 0
        fee_delta = fee_new - fee_old
        pathway_changed = old_e.pathway != new_e.pathway

        sign = "+" if fee_delta >= 0 else "-"
        summary = (
            f"DIFF LOG: {old_e.pathway.value} → {new_e.pathway.value} "
            f"({sign}₹{abs(fee_delta):,} fee, +{len(added)} docs"
            + (f", -{len(removed)} docs" if removed else "")
            + ")"
        )
        return PathwayDiff(
            previous_pathway=old_e.pathway,
            new_pathway=new_e.pathway,
            pathway_changed=pathway_changed,
            fee_delta_inr=fee_delta,
            added_documents=added,
            removed_documents=removed,
            changed_facts=changed_facts,
            summary=summary,
        )
