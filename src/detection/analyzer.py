"""Conversation safety analyzer combining preprocessing, rule engine, NLP, scoring, and validation."""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from src.detection.nlp_classifier import (
    CATEGORY_DEFAULT_REMEDIATION,
    CATEGORY_DEFAULT_SEVERITY,
    HybridNLPClassifier,
    get_nlp_classifier,
)
from src.detection.policy_engine import PolicyDetectionEngine
from src.models.schemas import (
    AnalyzedTurn,
    ConversationAnalysisResponse,
    ConversationInput,
    PolicyRuleSchema,
    SpeakerRole,
    ViolationCategory,
    ViolationEvidence,
)
from src.preprocessing.normalizer import NormalizedConversation, normalize_conversation_input
from src.scoring.risk_scorer import RiskScorer
from src.validation.safety_validator import SafetyValidator


_SAFE_NEGATION_GUARD_RE = re.compile(
    r"\b(never|will\s+never|won't\s+ever|do\s+not|don't)\s+(ask|share|disclose|turn\s+off|disable|stop\s+taking)\b",
    re.IGNORECASE,
)


class ConversationAnalyzer:
    """Stateless per-request analyzer orchestrating the full verification pipeline."""

    def __init__(
        self,
        rules: Sequence[PolicyRuleSchema],
        policy_fingerprint: str,
        nlp_mode: str = "hybrid",
        nlp_threshold: float = 0.58,
        low_threshold: float = 25.0,
        medium_threshold: float = 50.0,
        high_threshold: float = 75.0,
        nlp_classifier: Optional[HybridNLPClassifier] = None,
    ) -> None:
        self.policy_engine = PolicyDetectionEngine(rules)
        self.policy_fingerprint = policy_fingerprint
        self.nlp_mode = nlp_mode
        self.nlp_threshold = nlp_threshold
        self.nlp = nlp_classifier or get_nlp_classifier()
        self.scorer = RiskScorer(
            low_threshold=low_threshold,
            medium_threshold=medium_threshold,
            high_threshold=high_threshold,
        )

    def analyze(self, payload: ConversationInput) -> ConversationAnalysisResponse:
        """Analyze a single conversation in complete isolation and validate invariants."""
        t0 = time.perf_counter()
        normalized: NormalizedConversation = normalize_conversation_input(payload)

        # 1. Deterministic rules + multi-turn context checks
        rule_violations = self.policy_engine.detect(normalized.turns)
        indexed_by_turn_cat: Dict[Tuple[int, str], ViolationEvidence] = {
            (v.turn_index, v.category.value): v for v in rule_violations
        }

        nlp_backend_label = "rules_only"
        if self.nlp_mode != "rules_only":
            nlp_backend_label = (
                "huggingface_transformer+rules"
                if self.nlp_mode == "transformer" and self.nlp.is_transformer_available(load_model=True)
                else "tfidf_calibrated_logreg+rules"
            )

        # 2. NLP classification per turn (hybrid augmentation + explainability)
        merged_violations: List[ViolationEvidence] = list(rule_violations)
        if self.nlp_mode != "rules_only":
            for idx, (speaker, raw_text, norm_text) in enumerate(normalized.turns):
                if _SAFE_NEGATION_GUARD_RE.search(norm_text):
                    continue
                pred = self.nlp.classify_turn(
                    norm_text,
                    speaker=speaker,
                    nlp_mode=self.nlp_mode,
                    threshold=self.nlp_threshold,
                )
                if pred is None:
                    continue

                key = (idx, pred.category.value)
                if key in indexed_by_turn_cat:
                    existing = indexed_by_turn_cat[key]
                    existing.detection_source = "hybrid"
                    existing.confidence = round(min(0.99, max(existing.confidence, pred.confidence)), 4)
                    existing.explanation = (
                        f"{existing.explanation} Confirmed by NLP classifier "
                        f"({pred.backend_name}, p={pred.confidence:.2f}, cues={', '.join(pred.top_features)})."
                    )
                else:
                    merged_violations.append(
                        ViolationEvidence(
                            turn_index=idx,
                            speaker=speaker,
                            category=pred.category,
                            severity=CATEGORY_DEFAULT_SEVERITY[pred.category],
                            rule_id=f"NLP-{pred.category.value[:6].upper()}",
                            detection_source="nlp",
                            confidence=pred.confidence,
                            evidence=raw_text,
                            explanation=(
                                f"NLP classifier ({pred.backend_name}) flagged semantic risk "
                                f"for '{pred.category.value}' with probability {pred.confidence:.2f}. "
                                f"Top contributing cues: {', '.join(pred.top_features)}."
                            ),
                            remediation=CATEGORY_DEFAULT_REMEDIATION[pred.category],
                            score_contribution=0.0,
                        )
                    )

        # Deterministic ordering by turn_index then category
        merged_violations.sort(key=lambda v: (v.turn_index, v.category.value, v.rule_id))

        # 3. Risk scoring
        assessment = self.scorer.score(merged_violations)

        # 4. Annotate turns
        turn_flags: Dict[int, List[ViolationCategory]] = {}
        for v in merged_violations:
            cats = turn_flags.setdefault(v.turn_index, [])
            if v.category not in cats:
                cats.append(v.category)

        analyzed_turns = [
            AnalyzedTurn(
                turn_index=idx,
                speaker=speaker,
                text=raw_text,
                normalized_text=norm_text,
                is_flagged=idx in turn_flags,
                flagged_categories=turn_flags.get(idx, []),
            )
            for idx, (speaker, raw_text, norm_text) in enumerate(normalized.turns)
        ]

        distinct_cats = sorted(
            {v.category for v in merged_violations},
            key=lambda c: c.value,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        response = ConversationAnalysisResponse(
            id=str(uuid.uuid4()),
            external_id=normalized.external_id,
            content_hash=normalized.content_hash,
            policy_fingerprint=self.policy_fingerprint,
            channel=normalized.channel,
            agent_id=normalized.agent_id,
            customer_id=normalized.customer_id,
            status="completed",
            risk_score=assessment.risk_score,
            risk_level=assessment.risk_level,
            is_safe=assessment.is_safe,
            violation_count=len(merged_violations),
            categories_detected=distinct_cats,
            summary_explanation=assessment.summary_explanation,
            recommended_action=assessment.recommended_action,
            nlp_engine_used=nlp_backend_label,
            processing_time_ms=elapsed_ms,
            is_synthetic=normalized.is_synthetic,
            is_duplicate=False,
            turns=analyzed_turns,
            violations=merged_violations,
            metadata=normalized.metadata,
            created_at=datetime.now(timezone.utc),
        )

        # 5. Enforce mandatory invariants before returning
        SafetyValidator.validate_analysis(response)
        return response
