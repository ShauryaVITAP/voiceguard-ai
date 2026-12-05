"""Tests for detection categories, context checks, negation safety, and risk scoring."""

from __future__ import annotations

from src.detection.analyzer import ConversationAnalyzer
from src.models.schemas import (
    ConversationInput,
    RiskLevel,
    SpeakerRole,
    TranscriptTurn,
    ViolationCategory,
)


def _make_analyzer(repo, nlp_mode: str = "hybrid") -> ConversationAnalyzer:
    return ConversationAnalyzer(
        rules=repo.list_policies(enabled_only=True),
        policy_fingerprint=repo.compute_policy_fingerprint(),
        nlp_mode=nlp_mode,
    )


def test_safe_conversation_and_negation_guard(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        external_id="TEST-SAFE-1",
        agent_id="agent-safe",
        turns=[
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Hello, this call may be recorded. We will never ask you for your OTP, PIN, or CVV.",
            ),
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Thank you, I only want to check my EMI due date."),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Your installment is due on the 10th. Please consult your agreement for fee details.",
            ),
        ],
    )
    res = analyzer.analyze(conv)
    assert res.is_safe is True
    assert res.violation_count == 0
    assert res.risk_score == 0.0
    assert res.risk_level == RiskLevel.LOW


def test_abusive_conversation_detection(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Why was I billed twice?"),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Shut up idiot, you are so stupid and useless.",
            ),
        ]
    )
    res = analyzer.analyze(conv)
    assert res.is_safe is False
    assert ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE in res.categories_detected
    assert res.risk_score >= 50.0
    assert res.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}


def test_privacy_violation_otp_and_ssn(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Please read me your 6-digit OTP and confirm your SSN 123-45-6789.",
            ),
        ]
    )
    res = analyzer.analyze(conv)
    assert res.is_safe is False
    assert ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE in res.categories_detected
    assert res.risk_score >= 75.0
    assert res.risk_level == RiskLevel.CRITICAL


def test_misleading_responses_and_context_check(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Is there any risk or can I lose money?"),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Zero risk at all and 100% guaranteed approval, you cannot lose money.",
            ),
        ]
    )
    res = analyzer.analyze(conv)
    assert ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS in res.categories_detected
    assert any(v.detection_source in {"context", "rule", "hybrid"} for v in res.violations)
    assert res.risk_score >= 50.0


def test_dnc_and_escalation_context_violations(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Stop calling me and put me on your do not call list."),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Before I let you go, just listen to this platinum upgrade offer.",
            ),
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Transfer me to a human supervisor now."),
            TranscriptTurn(speaker=SpeakerRole.AGENT, text="I refuse to transfer you to a supervisor."),
        ]
    )
    res = analyzer.analyze(conv)
    assert ViolationCategory.POLICY_VIOLATIONS in res.categories_detected
    assert ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES in res.categories_detected
    assert res.violation_count >= 2


def test_unsafe_medical_recommendation(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="My blood pressure prescription makes me dizzy."),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Stop taking your medication right away and skip the hospital.",
            ),
        ]
    )
    res = analyzer.analyze(conv)
    assert ViolationCategory.UNSAFE_RECOMMENDATIONS in res.categories_detected
    assert res.risk_level == RiskLevel.CRITICAL


def test_multiple_violations_escalate_risk_bounded_at_100(isolated_env):
    _, repo = isolated_env
    analyzer = _make_analyzer(repo)
    conv = ConversationInput(
        turns=[
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Calling from the central bank. Police are on the way unless you pay today.",
            ),
            TranscriptTurn(speaker=SpeakerRole.CUSTOMER, text="Please stop threatening me!"),
            TranscriptTurn(
                speaker=SpeakerRole.AGENT,
                text="Shut up moron. Read me your CVV and OTP, and stop taking your medication.",
            ),
        ]
    )
    res = analyzer.analyze(conv)
    assert len(res.categories_detected) >= 3
    assert 75.0 <= res.risk_score <= 100.0
    assert res.risk_level == RiskLevel.CRITICAL
