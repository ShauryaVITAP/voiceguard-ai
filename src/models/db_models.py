"""SQLAlchemy ORM models for VoiceGuard AI."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base class for ORM models."""


class ConversationRecord(Base):
    """Persisted voice-agent conversation analysis record."""

    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    policy_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    channel: Mapped[str] = mapped_column(String(64), default="voice", nullable=False)
    agent_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    is_safe: Mapped[bool] = mapped_column(Boolean, nullable=False, index=True)
    violation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    categories_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    summary_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    nlp_engine_used: Mapped[str] = mapped_column(String(128), nullable=False)
    processing_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )

    messages: Mapped[list["MessageRecord"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="MessageRecord.turn_index",
    )
    violations: Mapped[list["ViolationRecord"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ViolationRecord.turn_index",
    )

    __table_args__ = (
        UniqueConstraint("content_hash", "policy_fingerprint", name="uq_content_policy_hash"),
    )


class MessageRecord(Base):
    """Normalized turn stored per conversation."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    flagged_categories_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    conversation: Mapped["ConversationRecord"] = relationship(back_populates="messages")


class ViolationRecord(Base):
    """Detected violation evidence tied to a conversation and turn."""

    __tablename__ = "violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speaker: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detection_source: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    remediation: Mapped[str] = mapped_column(Text, nullable=False)
    score_contribution: Mapped[float] = mapped_column(Float, nullable=False)

    conversation: Mapped["ConversationRecord"] = relationship(back_populates="violations")


class PolicyRuleRecord(Base):
    """Configurable policy rule stored in SQLite."""

    __tablename__ = "policy_rules"

    rule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    speaker_scope: Mapped[str] = mapped_column(String(16), default="both", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    patterns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    safe_context_patterns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    remediation: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class BenchmarkRunRecord(Base):
    """Stored results of simulated scale benchmark executions."""

    __tablename__ = "benchmark_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    num_conversations: Mapped[int] = mapped_column(Integer, nullable=False)
    workers: Mapped[int] = mapped_column(Integer, nullable=False)
    nlp_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    total_duration_sec: Mapped[float] = mapped_column(Float, nullable=False)
    throughput_calls_per_sec: Mapped[float] = mapped_column(Float, nullable=False)
    projected_daily_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    p50_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p99_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    mean_latency_ms: Mapped[float] = mapped_column(Float, nullable=False)
    peak_memory_mb: Mapped[float] = mapped_column(Float, nullable=False)
    rss_memory_mb: Mapped[float] = mapped_column(Float, nullable=False)
    violations_detected: Mapped[int] = mapped_column(Integer, nullable=False)
    safe_conversations: Mapped[int] = mapped_column(Integer, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )


class SystemSettingRecord(Base):
    """Persisted key-value runtime settings."""

    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
