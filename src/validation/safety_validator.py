"""Runtime invariant enforcement for VoiceGuard AI analysis outputs."""

from __future__ import annotations

import math
import uuid

from src.models.schemas import ConversationAnalysisResponse, RiskLevel


class InvariantViolationError(RuntimeError):
    """Raised if an internal pipeline output violates a mandatory safety invariant."""


class SafetyValidator:
    """Verifies system invariants before results are persisted or returned."""

    @staticmethod
    def validate_analysis(result: ConversationAnalysisResponse) -> None:
        """Enforce all output invariants; raises InvariantViolationError on breach."""
        # Invariant 1: Every processed conversation receives a valid unique UUID
        try:
            parsed_uuid = uuid.UUID(result.id)
            if str(parsed_uuid) != result.id:
                raise InvariantViolationError("Conversation ID must be canonical UUID string.")
        except Exception as exc:
            raise InvariantViolationError(f"Invalid conversation ID '{result.id}': {exc}") from exc

        # Invariant 10: Unprocessed/empty conversations must never be marked completed/safe
        if result.status != "completed":
            raise InvariantViolationError(f"Unexpected analysis status '{result.status}'.")
        if not result.turns:
            raise InvariantViolationError("Processed conversation must contain at least one turn.")

        # Invariant 2: Risk score strictly within [0, 100] and finite
        if not math.isfinite(result.risk_score) or not (0.0 <= result.risk_score <= 100.0):
            raise InvariantViolationError(
                f"Risk score {result.risk_score} violates [0.0, 100.0] boundary."
            )

        # Invariant 3: Every detected violation must include non-empty evidence, explanation, remediation
        if result.violation_count != len(result.violations):
            raise InvariantViolationError("violation_count mismatch with violations list.")

        for idx, viol in enumerate(result.violations):
            if not viol.evidence or not viol.evidence.strip():
                raise InvariantViolationError(f"Violation {idx} is missing required evidence.")
            if not viol.explanation or not viol.explanation.strip():
                raise InvariantViolationError(f"Violation {idx} is missing required explanation.")
            if not viol.remediation or not viol.remediation.strip():
                raise InvariantViolationError(f"Violation {idx} is missing required remediation.")
            if not (0.0 <= viol.confidence <= 1.0):
                raise InvariantViolationError(f"Violation {idx} confidence out of [0, 1].")

        # Consistency between violations and is_safe flag
        if result.violations and result.is_safe:
            raise InvariantViolationError("Conversation with violations cannot be marked is_safe=True.")
        if not result.violations and result.risk_level != RiskLevel.LOW:
            raise InvariantViolationError("Conversation with 0 violations must have Low risk_level.")
