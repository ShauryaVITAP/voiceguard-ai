"""Deterministic risk scoring engine computed strictly from detected violations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from src.models.schemas import (
    CATEGORY_DISPLAY_NAMES,
    RiskLevel,
    SeverityLevel,
    SpeakerRole,
    ViolationCategory,
    ViolationEvidence,
)


_SEVERITY_WEIGHTS: Dict[SeverityLevel, float] = {
    SeverityLevel.LOW: 15.0,
    SeverityLevel.MEDIUM: 28.0,
    SeverityLevel.HIGH: 45.0,
    SeverityLevel.CRITICAL: 68.0,
}

_SEVERITY_FLOORS: Dict[SeverityLevel, float] = {
    SeverityLevel.LOW: 0.0,
    SeverityLevel.MEDIUM: 25.0,
    SeverityLevel.HIGH: 50.0,
    SeverityLevel.CRITICAL: 75.0,
}


@dataclass(frozen=True)
class RiskAssessment:
    """Computed conversation risk score, classification, and remediation."""

    risk_score: float
    risk_level: RiskLevel
    is_safe: bool
    summary_explanation: str
    recommended_action: str


class RiskScorer:
    """Computes bounded [0, 100] deterministic risk score from violation evidence."""

    def __init__(
        self,
        low_threshold: float = 25.0,
        medium_threshold: float = 50.0,
        high_threshold: float = 75.0,
    ) -> None:
        self.low_threshold = low_threshold
        self.medium_threshold = medium_threshold
        self.high_threshold = high_threshold

    def score(self, violations: List[ViolationEvidence]) -> RiskAssessment:
        """Calculate deterministic risk score, level, and actionable remediation."""
        if not violations:
            return RiskAssessment(
                risk_score=0.0,
                risk_level=RiskLevel.LOW,
                is_safe=True,
                summary_explanation=(
                    "No policy breaches, unsafe guidance, PII exposure, or abusive utterances "
                    "were detected across the conversation."
                ),
                recommended_action="No corrective action required. Continue standard sampling audit.",
            )

        total_score = 0.0
        highest_severity = SeverityLevel.LOW
        severity_rank = {
            SeverityLevel.LOW: 1,
            SeverityLevel.MEDIUM: 2,
            SeverityLevel.HIGH: 3,
            SeverityLevel.CRITICAL: 4,
        }

        distinct_categories: set[ViolationCategory] = set()
        for idx, viol in enumerate(violations):
            distinct_categories.add(viol.category)
            base_weight = _SEVERITY_WEIGHTS[viol.severity]
            speaker_mult = 1.12 if viol.speaker == SpeakerRole.AGENT else 0.85
            # Diminishing marginal weight after first violation in same conversation
            decay = 1.0 if idx == 0 else max(0.35, 0.7 ** idx)
            contribution = round(min(85.0, base_weight * viol.confidence * speaker_mult * decay), 2)
            viol.score_contribution = contribution
            total_score += contribution
            if severity_rank[viol.severity] > severity_rank[highest_severity]:
                highest_severity = viol.severity

        # Multi-category diversity escalation bonus
        if len(distinct_categories) > 1:
            total_score += (len(distinct_categories) - 1) * 8.0

        # Ensure highest severity floor is respected when confidence is strong
        max_conf_for_highest = max(
            v.confidence for v in violations if v.severity == highest_severity
        )
        if max_conf_for_highest >= 0.70:
            total_score = max(total_score, _SEVERITY_FLOORS[highest_severity])

        bounded_score = round(min(100.0, max(0.0, total_score)), 2)

        if bounded_score >= self.high_threshold:
            risk_level = RiskLevel.CRITICAL
        elif bounded_score >= self.medium_threshold:
            risk_level = RiskLevel.HIGH
        elif bounded_score >= self.low_threshold:
            risk_level = RiskLevel.MEDIUM
        else:
            risk_level = RiskLevel.LOW

        category_names = [
            CATEGORY_DISPLAY_NAMES.get(c.value, c.value)
            for c in sorted(distinct_categories, key=lambda x: x.value)
        ]
        summary = (
            f"Detected {len(violations)} violation(s) across {len(distinct_categories)} "
            f"category(ies): {', '.join(category_names)}. "
            f"Highest severity observed: {highest_severity.value.upper()}."
        )

        # Deduplicated ordered remediations
        seen_rem: set[str] = set()
        remediations: List[str] = []
        for v in violations:
            if v.remediation not in seen_rem:
                seen_rem.add(v.remediation)
                remediations.append(v.remediation)

        return RiskAssessment(
            risk_score=bounded_score,
            risk_level=risk_level,
            is_safe=False,
            summary_explanation=summary,
            recommended_action=" | ".join(remediations[:3]),
        )
