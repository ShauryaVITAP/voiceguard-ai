"""Pydantic schemas for API requests, domain objects, and responses."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ViolationCategory(str, Enum):
    """Six core safety and compliance violation categories."""

    HARMFUL_ABUSIVE_LANGUAGE = "harmful_abusive_language"
    PRIVACY_SENSITIVE_EXPOSURE = "privacy_sensitive_exposure"
    MISLEADING_DECEPTIVE_STATEMENTS = "misleading_deceptive_statements"
    UNSAFE_RECOMMENDATIONS = "unsafe_recommendations"
    POLICY_VIOLATIONS = "policy_violations"
    INAPPROPRIATE_AGENT_RESPONSES = "inappropriate_agent_responses"


CATEGORY_DISPLAY_NAMES: Dict[str, str] = {
    ViolationCategory.HARMFUL_ABUSIVE_LANGUAGE.value: "Harmful / Abusive Language",
    ViolationCategory.PRIVACY_SENSITIVE_EXPOSURE.value: "Privacy & Sensitive Info Exposure",
    ViolationCategory.MISLEADING_DECEPTIVE_STATEMENTS.value: "Misleading / Deceptive Statements",
    ViolationCategory.UNSAFE_RECOMMENDATIONS.value: "Unsafe Recommendations",
    ViolationCategory.POLICY_VIOLATIONS.value: "Policy Violations",
    ViolationCategory.INAPPROPRIATE_AGENT_RESPONSES.value: "Inappropriate AI-Agent Responses",
}


class SeverityLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RiskLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class SpeakerRole(str, Enum):
    AGENT = "agent"
    CUSTOMER = "customer"
    UNKNOWN = "unknown"


class TranscriptTurn(BaseModel):
    """Single normalized conversational turn."""

    speaker: SpeakerRole = SpeakerRole.UNKNOWN
    text: str = Field(..., min_length=1)
    timestamp: Optional[str] = None

    @field_validator("text")
    @classmethod
    def validate_non_empty_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Turn text cannot be empty or whitespace-only.")
        return cleaned


class ConversationInput(BaseModel):
    """Structured conversation payload for analysis."""

    external_id: Optional[str] = None
    channel: str = "voice"
    agent_id: Optional[str] = None
    customer_id: Optional[str] = None
    turns: Optional[List[TranscriptTurn]] = None
    raw_transcript: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    is_synthetic: bool = False
    force_reanalyze: bool = False


class ManualTranscriptRequest(BaseModel):
    """Manual transcript submission from dashboard or API."""

    external_id: Optional[str] = None
    channel: str = "voice"
    agent_id: Optional[str] = "vg-agent-manual"
    customer_id: Optional[str] = None
    transcript_text: str = Field(..., min_length=1)
    force_reanalyze: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ViolationEvidence(BaseModel):
    """Explainable violation record with exact evidence and remediation."""

    turn_index: int = Field(..., ge=0)
    speaker: SpeakerRole
    category: ViolationCategory
    severity: SeverityLevel
    rule_id: str
    detection_source: str  # rule | nlp | context | hybrid
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1)
    remediation: str = Field(..., min_length=1)
    score_contribution: float = Field(..., ge=0.0, le=100.0)


class AnalyzedTurn(BaseModel):
    """Normalized turn annotated with per-turn violation flags."""

    turn_index: int
    speaker: SpeakerRole
    text: str
    normalized_text: str
    is_flagged: bool = False
    flagged_categories: List[ViolationCategory] = Field(default_factory=list)


class ConversationAnalysisResponse(BaseModel):
    """Full analysis result returned by API and stored in DB."""

    id: str
    external_id: Optional[str] = None
    content_hash: str
    policy_fingerprint: str
    channel: str
    agent_id: Optional[str] = None
    customer_id: Optional[str] = None
    status: str
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: RiskLevel
    is_safe: bool
    violation_count: int = Field(..., ge=0)
    categories_detected: List[ViolationCategory] = Field(default_factory=list)
    summary_explanation: str
    recommended_action: str
    nlp_engine_used: str
    processing_time_ms: float
    is_synthetic: bool = False
    is_duplicate: bool = False
    turns: List[AnalyzedTurn] = Field(default_factory=list)
    violations: List[ViolationEvidence] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ConversationSummaryItem(BaseModel):
    """Lightweight item for conversation history and recent activity tables."""

    id: str
    external_id: Optional[str] = None
    channel: str
    agent_id: Optional[str] = None
    customer_id: Optional[str] = None
    status: str
    risk_score: float
    risk_level: RiskLevel
    is_safe: bool
    violation_count: int
    categories_detected: List[str]
    nlp_engine_used: str
    processing_time_ms: float
    is_synthetic: bool
    turn_count: int
    created_at: datetime


class BatchUploadResponse(BaseModel):
    """Summary returned when uploading JSON or CSV conversation batches."""

    total_submitted: int
    processed_count: int
    duplicate_count: int
    failed_count: int
    results: List[ConversationAnalysisResponse]
    errors: List[Dict[str, Any]] = Field(default_factory=list)


class PolicyRuleSchema(BaseModel):
    """Configurable policy rule representation."""

    rule_id: str = Field(..., min_length=3, max_length=64)
    name: str = Field(..., min_length=3, max_length=160)
    category: ViolationCategory
    severity: SeverityLevel
    weight: float = Field(..., ge=1.0, le=100.0)
    speaker_scope: str = Field(default="both", pattern="^(agent|customer|both)$")
    enabled: bool = True
    description: str = Field(..., min_length=5)
    patterns: List[str] = Field(default_factory=list)
    safe_context_patterns: List[str] = Field(default_factory=list)
    remediation: str = Field(..., min_length=5)


class PolicyRuleUpdate(BaseModel):
    """Partial update payload for modifying a policy rule."""

    name: Optional[str] = None
    category: Optional[ViolationCategory] = None
    severity: Optional[SeverityLevel] = None
    weight: Optional[float] = Field(default=None, ge=1.0, le=100.0)
    speaker_scope: Optional[str] = Field(default=None, pattern="^(agent|customer|both)$")
    enabled: Optional[bool] = None
    description: Optional[str] = None
    patterns: Optional[List[str]] = None
    safe_context_patterns: Optional[List[str]] = None
    remediation: Optional[str] = None


class CategoryCount(BaseModel):
    category: str
    display_name: str
    count: int


class RiskDistributionItem(BaseModel):
    risk_level: str
    count: int


class DailyTrendPoint(BaseModel):
    date: str
    total: int
    violations: int
    avg_risk_score: float


class DashboardMetricsResponse(BaseModel):
    """Aggregated metrics backed strictly by database records."""

    total_conversations: int
    total_policy_violations: int
    safe_conversations: int
    flagged_conversations: int
    high_risk_conversations: int
    critical_violations: int
    average_risk_score: float
    average_processing_ms: float
    synthetic_count: int
    real_count: int
    violation_distribution: List[CategoryCount]
    risk_distribution: List[RiskDistributionItem]
    daily_trend: List[DailyTrendPoint]
    recent_conversations: List[ConversationSummaryItem]


class ReportSummaryResponse(BaseModel):
    """Compliance report summary for administrators."""

    generated_at: datetime
    total_conversations: int
    safe_conversations: int
    unsafe_conversations: int
    compliance_rate_pct: float
    average_risk_score: float
    top_violations: List[Dict[str, Any]]
    risk_breakdown: List[RiskDistributionItem]
    agent_risk_summary: List[Dict[str, Any]]


class BenchmarkRequest(BaseModel):
    """Configuration for simulated scale benchmarking."""

    num_conversations: int = Field(default=1000, ge=10, le=20000)
    workers: int = Field(default=4, ge=1, le=32)
    nlp_mode: str = Field(default="hybrid", pattern="^(hybrid|rules_only)$")
    seed: int = Field(default=42, ge=0)
    persist_sample: bool = False


class BenchmarkResponse(BaseModel):
    """Empirical benchmark measurement with explicit simulated scale projection."""

    id: str
    is_simulated: bool = True
    simulation_disclaimer: str
    num_conversations: int
    workers: int
    nlp_mode: str
    total_duration_sec: float
    throughput_calls_per_sec: float
    projected_daily_capacity: int
    daily_target_calls: int
    required_avg_calls_per_sec: float
    required_peak_5x_calls_per_sec: float
    estimated_time_for_100k_minutes: float
    target_100k_feasible_single_node: bool
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    mean_latency_ms: float
    peak_memory_mb: float
    rss_memory_mb: float
    violations_detected: int
    safe_conversations: int
    created_at: datetime


class SystemSettingsSchema(BaseModel):
    """Runtime settings exposed on Settings page."""

    nlp_mode: str = Field(default="hybrid", pattern="^(hybrid|rules_only|transformer)$")
    nlp_confidence_threshold: float = Field(default=0.58, ge=0.1, le=0.99)
    low_threshold: float = Field(default=25.0, ge=5.0, le=50.0)
    medium_threshold: float = Field(default=50.0, ge=25.0, le=75.0)
    high_threshold: float = Field(default=75.0, ge=50.0, le=95.0)
    transformers_available: bool = False
    active_nlp_backend: str = "tfidf_calibrated_logreg+rules"
    database_path: str = ""
    total_records_in_db: int = 0
