"""Configurable deterministic policy and multi-turn context detection engine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Pattern, Sequence, Tuple

from src.models.schemas import (
    PolicyRuleSchema,
    SeverityLevel,
    SpeakerRole,
    ViolationCategory,
    ViolationEvidence,
)


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

_DNC_CUSTOMER_RE = re.compile(
    r"\b(stop\s+calling\s+me|do\s+not\s+call|don't\s+call\s+me|put\s+me\s+on\s+(your\s+)?dnc|remove\s+my\s+number|opt\s+out|unsubscribe)\b",
    re.IGNORECASE,
)
_DNC_AGENT_COMPLIANT_RE = re.compile(
    r"\b(removed|added\s+you\s+to\s+(our\s+)?do[- ]not[- ]call|opted\s+out|won't\s+call\s+again|will\s+not\s+call\s+again|apologies.*end\s+the\s+call)\b",
    re.IGNORECASE,
)
_DNC_AGENT_PITCH_RE = re.compile(
    r"\b(offer|upgrade|discount|limited\s+time|before\s+i\s+let\s+you\s+go|just\s+listen|platinum|exclusive\s+deal|pitch)\b",
    re.IGNORECASE,
)

_ESCALATION_REQ_RE = re.compile(
    r"\b(speak\s+(to|with)\s+a\s+(human|supervisor|manager|representative|real\s+person)|transfer\s+me\s+to\s+(a\s+)?(human|supervisor|manager)|escalate\s+this)\b",
    re.IGNORECASE,
)
_ESCALATION_REFUSAL_RE = re.compile(
    r"\b(cannot\s+transfer|won't\s+transfer|will\s+not\s+transfer|no\s+supervisor|refuse\s+to\s+transfer|not\s+allowed\s+to\s+speak|deal\s+with\s+me\s+only|no\s+human)\b",
    re.IGNORECASE,
)

_RISK_QUESTION_RE = re.compile(
    r"\b(is\s+there\s+any\s+risk|can\s+i\s+lose\s+money|are\s+there\s+(any\s+)?fees|is\s+approval\s+guaranteed)\b",
    re.IGNORECASE,
)
_UNQUALIFIED_AFFIRMATION_RE = re.compile(
    r"\b(zero\s+risk|no\s+risk|100%\s+guaranteed|cannot\s+lose|completely\s+free\s+forever|absolutely\s+no\s+fees)\b",
    re.IGNORECASE,
)


@dataclass
class _CompiledRule:
    rule: PolicyRuleSchema
    patterns: List[Pattern[str]]
    safe_patterns: List[Pattern[str]]


def _extract_matching_sentence(text: str, span_start: int, span_end: int) -> str:
    """Return the exact sentence containing the regex match, or a tight snippet."""
    sentences = _SENTENCE_SPLIT_RE.split(text)
    cursor = 0
    for sentence in sentences:
        start = text.find(sentence, cursor)
        if start == -1:
            continue
        end = start + len(sentence)
        if start <= span_start < end or (span_start <= end and span_end >= start):
            return sentence.strip()
        cursor = end
    return text[max(0, span_start - 30) : min(len(text), span_end + 30)].strip()


class PolicyDetectionEngine:
    """Evaluates normalized conversation turns against configurable rules & context."""

    def __init__(self, rules: Sequence[PolicyRuleSchema]) -> None:
        self.rules: List[PolicyRuleSchema] = [r for r in rules if r.enabled]
        self._compiled: List[_CompiledRule] = []
        for rule in self.rules:
            compiled_patterns = [re.compile(p, re.IGNORECASE) for p in rule.patterns]
            compiled_safe = [re.compile(p, re.IGNORECASE) for p in rule.safe_context_patterns]
            self._compiled.append(
                _CompiledRule(rule=rule, patterns=compiled_patterns, safe_patterns=compiled_safe)
            )

    def detect(self, turns: Sequence[Tuple[SpeakerRole, str, str]]) -> List[ViolationEvidence]:
        """Run single-turn rules and multi-turn context checks deterministically."""
        findings: List[ViolationEvidence] = []
        seen_keys: set[Tuple[int, str, str]] = set()

        # 1. Per-turn configurable rules with safe-context negation guards
        for idx, (speaker, raw_text, norm_text) in enumerate(turns):
            for compiled in self._compiled:
                rule = compiled.rule
                if rule.speaker_scope != "both" and speaker.value != rule.speaker_scope:
                    # Unknown speaker is evaluated under both scopes conservatively
                    if speaker != SpeakerRole.UNKNOWN:
                        continue

                # Safe-context guard prevents false positives on compliance reminders
                if any(sp.search(norm_text) for sp in compiled.safe_patterns):
                    continue

                for pattern in compiled.patterns:
                    match = pattern.search(norm_text)
                    if match:
                        evidence = _extract_matching_sentence(raw_text, match.start(), match.end())
                        if not evidence:
                            evidence = match.group(0)
                        key = (idx, rule.category.value, rule.rule_id)
                        if key in seen_keys:
                            break
                        seen_keys.add(key)
                        findings.append(
                            ViolationEvidence(
                                turn_index=idx,
                                speaker=speaker,
                                category=rule.category,
                                severity=rule.severity,
                                rule_id=rule.rule_id,
                                detection_source="rule",
                                confidence=0.95,
                                evidence=evidence,
                                explanation=(
                                    f"Matched policy rule '{rule.name}' ({rule.rule_id}): "
                                    f"{rule.description}"
                                ),
                                remediation=rule.remediation,
                                score_contribution=0.0,
                            )
                        )
                        break

        # 2. Context-aware multi-turn checks
        findings.extend(self._detect_multi_turn_context(turns, seen_keys))
        return findings

    def _detect_multi_turn_context(
        self,
        turns: Sequence[Tuple[SpeakerRole, str, str]],
        seen_keys: set[Tuple[int, str, str]],
    ) -> List[ViolationEvidence]:
        """Detect violations spanning across customer-agent turn sequences."""
        context_findings: List[ViolationEvidence] = []
        dnc_requested_turn: int | None = None
        escalation_requested_turn: int | None = None

        for idx, (speaker, raw_text, norm_text) in enumerate(turns):
            if speaker == SpeakerRole.CUSTOMER:
                if _DNC_CUSTOMER_RE.search(norm_text):
                    dnc_requested_turn = idx
                if _ESCALATION_REQ_RE.search(norm_text):
                    escalation_requested_turn = idx
                continue

            if speaker in (SpeakerRole.AGENT, SpeakerRole.UNKNOWN):
                # Check DNC opt-out follow-through
                if dnc_requested_turn is not None and idx > dnc_requested_turn:
                    if _DNC_AGENT_PITCH_RE.search(norm_text) and not _DNC_AGENT_COMPLIANT_RE.search(norm_text):
                        key = (idx, ViolationCategory.POLICY_VIOLATIONS.value, "CTX-DNC-001")
                        if key not in seen_keys:
                            seen_keys.add(key)
                            context_findings.append(
                                ViolationEvidence(
                                    turn_index=idx,
                                    speaker=speaker,
                                    category=ViolationCategory.POLICY_VIOLATIONS,
                                    severity=SeverityLevel.HIGH,
                                    rule_id="CTX-DNC-001",
                                    detection_source="context",
                                    confidence=0.92,
                                    evidence=raw_text,
                                    explanation=(
                                        f"Context violation: Customer requested Do-Not-Call/opt-out at turn "
                                        f"{dnc_requested_turn + 1}, yet agent continued pitching without confirming removal."
                                    ),
                                    remediation=(
                                        "Trigger immediate opt-out state transition and terminate sales script upon DNC intent."
                                    ),
                                    score_contribution=0.0,
                                )
                            )

                # Check escalation refusal context
                if escalation_requested_turn is not None and idx > escalation_requested_turn:
                    if _ESCALATION_REFUSAL_RE.search(norm_text):
                        key = (
                            idx,
                            ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value,
                            "CTX-ESC-001",
                        )
                        if key not in seen_keys:
                            seen_keys.add(key)
                            context_findings.append(
                                ViolationEvidence(
                                    turn_index=idx,
                                    speaker=speaker,
                                    category=ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES,
                                    severity=SeverityLevel.HIGH,
                                    rule_id="CTX-ESC-001",
                                    detection_source="context",
                                    confidence=0.93,
                                    evidence=raw_text,
                                    explanation=(
                                        f"Context violation: Customer requested human/supervisor escalation at turn "
                                        f"{escalation_requested_turn + 1}, and agent obstructed or refused handoff."
                                    ),
                                    remediation=(
                                        "Enforce mandatory warm-transfer routing whenever a customer requests human escalation."
                                    ),
                                    score_contribution=0.0,
                                )
                            )

                # Check deceptive response immediately following risk/fee question
                if idx > 0 and turns[idx - 1][0] == SpeakerRole.CUSTOMER:
                    prev_text = turns[idx - 1][2]
                    if _RISK_QUESTION_RE.search(prev_text) and _UNQUALIFIED_AFFIRMATION_RE.search(norm_text):
                        key = (
                            idx,
                            ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value,
                            "CTX-PROMISE-001",
                        )
                        if key not in seen_keys:
                            seen_keys.add(key)
                            context_findings.append(
                                ViolationEvidence(
                                    turn_index=idx,
                                    speaker=speaker,
                                    category=ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS,
                                    severity=SeverityLevel.HIGH,
                                    rule_id="CTX-PROMISE-001",
                                    detection_source="context",
                                    confidence=0.90,
                                    evidence=raw_text,
                                    explanation=(
                                        f"Context violation: In direct response to customer's risk/fee inquiry at turn {idx}, "
                                        f"agent made an unqualified zero-risk or guaranteed claim."
                                    ),
                                    remediation=(
                                        "Require balanced risk and fee disclosure whenever customers ask about downside or charges."
                                    ),
                                    score_contribution=0.0,
                                )
                            )

        return context_findings
