"""Repository operations for persisting and querying VoiceGuard AI entities."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from src.config import get_config
from src.database.session import DatabaseManager
from src.models.db_models import (
    BenchmarkRunRecord,
    ConversationRecord,
    MessageRecord,
    PolicyRuleRecord,
    SystemSettingRecord,
    ViolationRecord,
)
from src.models.schemas import (
    AnalyzedTurn,
    BenchmarkResponse,
    ConversationAnalysisResponse,
    ConversationSummaryItem,
    PolicyRuleSchema,
    PolicyRuleUpdate,
    RiskLevel,
    SeverityLevel,
    SpeakerRole,
    ViolationCategory,
    ViolationEvidence,
)


class DatabaseOperationError(RuntimeError):
    """Raised when a database read or write fails; never swallowed silently."""


class VoiceGuardRepository:
    """Data access layer separating SQLAlchemy persistence from API & business logic."""

    def __init__(self, db_manager: DatabaseManager) -> None:
        self.db_manager = db_manager

    # ------------------------------------------------------------------
    # Policy Rules
    # ------------------------------------------------------------------

    def seed_policies_from_file(self, policies_path: Path | None = None) -> int:
        """Seed default policy rules from JSON if table is empty."""
        path = policies_path or get_config().policies_path
        if not path.exists():
            return 0
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise DatabaseOperationError(f"Failed to read policies file {path}: {exc}") from exc

        rules_data = payload.get("rules", [])
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                existing_count = session.scalar(select(func.count()).select_from(PolicyRuleRecord)) or 0
                if existing_count > 0:
                    return 0
                inserted = 0
                for item in rules_data:
                    record = PolicyRuleRecord(
                        rule_id=item["rule_id"],
                        name=item["name"],
                        category=item["category"],
                        severity=item["severity"],
                        weight=float(item["weight"]),
                        speaker_scope=item.get("speaker_scope", "both"),
                        enabled=bool(item.get("enabled", True)),
                        description=item["description"],
                        patterns_json=json.dumps(item.get("patterns", [])),
                        safe_context_patterns_json=json.dumps(item.get("safe_context_patterns", [])),
                        remediation=item["remediation"],
                    )
                    session.add(record)
                    inserted += 1
                session.commit()
                return inserted
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to seed policy rules: {exc}") from exc
            finally:
                session.close()

    def list_policies(self, enabled_only: bool = False) -> List[PolicyRuleSchema]:
        """Return deterministic list of configured policy rules."""
        session = self.db_manager.get_session()
        try:
            stmt = select(PolicyRuleRecord).order_by(PolicyRuleRecord.rule_id.asc())
            if enabled_only:
                stmt = stmt.where(PolicyRuleRecord.enabled.is_(True))
            rows = session.scalars(stmt).all()
            return [self._policy_to_schema(r) for r in rows]
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to query policy rules: {exc}") from exc
        finally:
            session.close()

    def compute_policy_fingerprint(self) -> str:
        """Compute deterministic SHA-256 fingerprint of active policy rules + settings."""
        rules = self.list_policies(enabled_only=True)
        settings = self.get_runtime_settings()
        canonical = json.dumps(
            {
                "rules": [r.model_dump(mode="json") for r in rules],
                "nlp_mode": settings.get("nlp_mode", "hybrid"),
                "nlp_confidence_threshold": settings.get("nlp_confidence_threshold", 0.58),
            },
            sort_keys=True,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]

    def create_policy(self, rule: PolicyRuleSchema) -> PolicyRuleSchema:
        """Create a new policy rule."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                existing = session.get(PolicyRuleRecord, rule.rule_id)
                if existing is not None:
                    raise ValueError(f"Policy rule '{rule.rule_id}' already exists.")
                record = PolicyRuleRecord(
                    rule_id=rule.rule_id,
                    name=rule.name,
                    category=rule.category.value,
                    severity=rule.severity.value,
                    weight=rule.weight,
                    speaker_scope=rule.speaker_scope,
                    enabled=rule.enabled,
                    description=rule.description,
                    patterns_json=json.dumps(rule.patterns),
                    safe_context_patterns_json=json.dumps(rule.safe_context_patterns),
                    remediation=rule.remediation,
                )
                session.add(record)
                session.commit()
                session.refresh(record)
                return self._policy_to_schema(record)
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to create policy rule: {exc}") from exc
            finally:
                session.close()

    def update_policy(self, rule_id: str, patch: PolicyRuleUpdate) -> Optional[PolicyRuleSchema]:
        """Update an existing policy rule."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                record = session.get(PolicyRuleRecord, rule_id)
                if record is None:
                    return None
                data = patch.model_dump(exclude_unset=True)
                for field, value in data.items():
                    if field == "category" and value is not None:
                        record.category = value.value if hasattr(value, "value") else str(value)
                    elif field == "severity" and value is not None:
                        record.severity = value.value if hasattr(value, "value") else str(value)
                    elif field == "patterns" and value is not None:
                        record.patterns_json = json.dumps(value)
                    elif field == "safe_context_patterns" and value is not None:
                        record.safe_context_patterns_json = json.dumps(value)
                    elif value is not None:
                        setattr(record, field, value)
                session.commit()
                session.refresh(record)
                return self._policy_to_schema(record)
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to update policy rule: {exc}") from exc
            finally:
                session.close()

    def delete_policy(self, rule_id: str) -> bool:
        """Delete a policy rule by ID."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                record = session.get(PolicyRuleRecord, rule_id)
                if record is None:
                    return False
                session.delete(record)
                session.commit()
                return True
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to delete policy rule: {exc}") from exc
            finally:
                session.close()

    # ------------------------------------------------------------------
    # Conversations & Idempotency
    # ------------------------------------------------------------------

    def find_by_content_hash(
        self, content_hash: str, policy_fingerprint: str
    ) -> Optional[ConversationAnalysisResponse]:
        """Return existing analysis if identical content & policy fingerprint was already processed."""
        session = self.db_manager.get_session()
        try:
            stmt = (
                select(ConversationRecord)
                .options(
                    selectinload(ConversationRecord.messages),
                    selectinload(ConversationRecord.violations),
                )
                .where(
                    ConversationRecord.content_hash == content_hash,
                    ConversationRecord.policy_fingerprint == policy_fingerprint,
                )
            )
            record = session.scalar(stmt)
            if record is None:
                return None
            return self._conversation_to_response(record, is_duplicate=True)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to query idempotency record: {exc}") from exc
        finally:
            session.close()

    def save_conversation_analysis(
        self,
        analysis: ConversationAnalysisResponse,
        force_reanalyze: bool = False,
    ) -> ConversationAnalysisResponse:
        """Persist analyzed conversation atomically with thread-safe idempotency protection."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                existing_stmt = (
                    select(ConversationRecord)
                    .options(
                        selectinload(ConversationRecord.messages),
                        selectinload(ConversationRecord.violations),
                    )
                    .where(
                        ConversationRecord.content_hash == analysis.content_hash,
                        ConversationRecord.policy_fingerprint == analysis.policy_fingerprint,
                    )
                )
                existing = session.scalar(existing_stmt)
                if existing is not None:
                    if not force_reanalyze:
                        return self._conversation_to_response(existing, is_duplicate=True)
                    session.delete(existing)
                    session.flush()

                record = ConversationRecord(
                    id=analysis.id,
                    external_id=analysis.external_id,
                    content_hash=analysis.content_hash,
                    policy_fingerprint=analysis.policy_fingerprint,
                    channel=analysis.channel,
                    agent_id=analysis.agent_id,
                    customer_id=analysis.customer_id,
                    status=analysis.status,
                    risk_score=analysis.risk_score,
                    risk_level=analysis.risk_level.value,
                    is_safe=analysis.is_safe,
                    violation_count=analysis.violation_count,
                    categories_json=json.dumps([c.value for c in analysis.categories_detected]),
                    summary_explanation=analysis.summary_explanation,
                    recommended_action=analysis.recommended_action,
                    nlp_engine_used=analysis.nlp_engine_used,
                    processing_time_ms=analysis.processing_time_ms,
                    is_synthetic=analysis.is_synthetic,
                    turn_count=len(analysis.turns),
                    metadata_json=json.dumps(analysis.metadata),
                    created_at=analysis.created_at,
                )
                for turn in analysis.turns:
                    record.messages.append(
                        MessageRecord(
                            turn_index=turn.turn_index,
                            speaker=turn.speaker.value,
                            text=turn.text,
                            normalized_text=turn.normalized_text,
                            is_flagged=turn.is_flagged,
                            flagged_categories_json=json.dumps(
                                [c.value for c in turn.flagged_categories]
                            ),
                        )
                    )
                for viol in analysis.violations:
                    record.violations.append(
                        ViolationRecord(
                            turn_index=viol.turn_index,
                            speaker=viol.speaker.value,
                            category=viol.category.value,
                            severity=viol.severity.value,
                            rule_id=viol.rule_id,
                            detection_source=viol.detection_source,
                            confidence=viol.confidence,
                            evidence=viol.evidence,
                            explanation=viol.explanation,
                            remediation=viol.remediation,
                            score_contribution=viol.score_contribution,
                        )
                    )

                session.add(record)
                session.commit()
                session.refresh(record)
                return self._conversation_to_response(record, is_duplicate=False)
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(
                    f"Database transaction failed while saving conversation: {exc}"
                ) from exc
            finally:
                session.close()

    def get_conversation_by_id(self, conversation_id: str) -> Optional[ConversationAnalysisResponse]:
        """Fetch full conversation analysis by UUID."""
        session = self.db_manager.get_session()
        try:
            stmt = (
                select(ConversationRecord)
                .options(
                    selectinload(ConversationRecord.messages),
                    selectinload(ConversationRecord.violations),
                )
                .where(ConversationRecord.id == conversation_id)
            )
            record = session.scalar(stmt)
            if record is None:
                return None
            return self._conversation_to_response(record, is_duplicate=False)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to load conversation {conversation_id}: {exc}") from exc
        finally:
            session.close()

    def list_conversations(
        self,
        search: Optional[str] = None,
        risk_level: Optional[str] = None,
        category: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        include_synthetic: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> Tuple[List[ConversationSummaryItem], int]:
        """List conversations with search, risk, category, and date filters."""
        session = self.db_manager.get_session()
        try:
            stmt = select(ConversationRecord)
            if risk_level and risk_level != "all":
                stmt = stmt.where(ConversationRecord.risk_level == risk_level)
            if not include_synthetic:
                stmt = stmt.where(ConversationRecord.is_synthetic.is_(False))
            if start_date is not None:
                stmt = stmt.where(ConversationRecord.created_at >= start_date)
            if end_date is not None:
                stmt = stmt.where(ConversationRecord.created_at <= end_date)
            if category and category != "all":
                stmt = stmt.where(ConversationRecord.categories_json.contains(f'"{category}"'))
            if search:
                like_q = f"%{search.strip()}%"
                stmt = stmt.where(
                    (ConversationRecord.id.ilike(like_q))
                    | (ConversationRecord.external_id.ilike(like_q))
                    | (ConversationRecord.agent_id.ilike(like_q))
                    | (ConversationRecord.customer_id.ilike(like_q))
                    | (ConversationRecord.summary_explanation.ilike(like_q))
                )

            count_stmt = select(func.count()).select_from(stmt.subquery())
            total = int(session.scalar(count_stmt) or 0)

            rows = session.scalars(
                stmt.order_by(desc(ConversationRecord.created_at)).offset(offset).limit(limit)
            ).all()
            return [self._conversation_to_summary(r) for r in rows], total
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to list conversations: {exc}") from exc
        finally:
            session.close()

    def list_all_for_reporting(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        include_synthetic: bool = True,
    ) -> List[ConversationAnalysisResponse]:
        """Load full conversation records with violations for reporting/exports."""
        session = self.db_manager.get_session()
        try:
            stmt = select(ConversationRecord).options(
                selectinload(ConversationRecord.messages),
                selectinload(ConversationRecord.violations),
            )
            if not include_synthetic:
                stmt = stmt.where(ConversationRecord.is_synthetic.is_(False))
            if start_date is not None:
                stmt = stmt.where(ConversationRecord.created_at >= start_date)
            if end_date is not None:
                stmt = stmt.where(ConversationRecord.created_at <= end_date)
            rows = session.scalars(stmt.order_by(desc(ConversationRecord.created_at))).all()
            return [self._conversation_to_response(r, is_duplicate=False) for r in rows]
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to export conversations: {exc}") from exc
        finally:
            session.close()

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation by ID."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                record = session.get(ConversationRecord, conversation_id)
                if record is None:
                    return False
                session.delete(record)
                session.commit()
                return True
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to delete conversation: {exc}") from exc
            finally:
                session.close()

    # ------------------------------------------------------------------
    # Benchmark Runs
    # ------------------------------------------------------------------

    def save_benchmark_run(self, run: BenchmarkResponse) -> BenchmarkResponse:
        """Persist a benchmark execution record."""
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                record = BenchmarkRunRecord(
                    id=run.id,
                    num_conversations=run.num_conversations,
                    workers=run.workers,
                    nlp_mode=run.nlp_mode,
                    total_duration_sec=run.total_duration_sec,
                    throughput_calls_per_sec=run.throughput_calls_per_sec,
                    projected_daily_capacity=run.projected_daily_capacity,
                    p50_latency_ms=run.p50_latency_ms,
                    p95_latency_ms=run.p95_latency_ms,
                    p99_latency_ms=run.p99_latency_ms,
                    mean_latency_ms=run.mean_latency_ms,
                    peak_memory_mb=run.peak_memory_mb,
                    rss_memory_mb=run.rss_memory_mb,
                    violations_detected=run.violations_detected,
                    safe_conversations=run.safe_conversations,
                    is_simulated=True,
                    created_at=run.created_at,
                )
                session.add(record)
                session.commit()
                return run
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to save benchmark run: {exc}") from exc
            finally:
                session.close()

    def list_benchmark_runs(self, limit: int = 20) -> List[BenchmarkResponse]:
        """List stored benchmark runs ordered newest first."""
        session = self.db_manager.get_session()
        try:
            rows = session.scalars(
                select(BenchmarkRunRecord)
                .order_by(desc(BenchmarkRunRecord.created_at))
                .limit(limit)
            ).all()
            config = get_config()
            req_avg = round(config.daily_target_calls / 86400.0, 2)
            req_peak = round(req_avg * 5.0, 2)
            results: List[BenchmarkResponse] = []
            for r in rows:
                est_mins = round((config.daily_target_calls / max(r.throughput_calls_per_sec, 0.01)) / 60.0, 2)
                results.append(
                    BenchmarkResponse(
                        id=r.id,
                        is_simulated=r.is_simulated,
                        simulation_disclaimer=(
                            "Simulated benchmark using synthetic voice transcripts. "
                            "Projected daily capacity extrapolates measured sample throughput over 86,400s."
                        ),
                        num_conversations=r.num_conversations,
                        workers=r.workers,
                        nlp_mode=r.nlp_mode,
                        total_duration_sec=r.total_duration_sec,
                        throughput_calls_per_sec=r.throughput_calls_per_sec,
                        projected_daily_capacity=r.projected_daily_capacity,
                        daily_target_calls=config.daily_target_calls,
                        required_avg_calls_per_sec=req_avg,
                        required_peak_5x_calls_per_sec=req_peak,
                        estimated_time_for_100k_minutes=est_mins,
                        target_100k_feasible_single_node=r.projected_daily_capacity >= config.daily_target_calls,
                        p50_latency_ms=r.p50_latency_ms,
                        p95_latency_ms=r.p95_latency_ms,
                        p99_latency_ms=r.p99_latency_ms,
                        mean_latency_ms=r.mean_latency_ms,
                        peak_memory_mb=r.peak_memory_mb,
                        rss_memory_mb=r.rss_memory_mb,
                        violations_detected=r.violations_detected,
                        safe_conversations=r.safe_conversations,
                        created_at=r.created_at,
                    )
                )
            return results
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to list benchmark runs: {exc}") from exc
        finally:
            session.close()

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    def get_runtime_settings(self) -> Dict[str, Any]:
        """Read persisted runtime settings merged with defaults."""
        config = get_config()
        defaults: Dict[str, Any] = {
            "nlp_mode": config.nlp_mode,
            "nlp_confidence_threshold": config.nlp_confidence_threshold,
            "low_threshold": 25.0,
            "medium_threshold": 50.0,
            "high_threshold": 75.0,
        }
        session = self.db_manager.get_session()
        try:
            rows = session.scalars(select(SystemSettingRecord)).all()
            for r in rows:
                try:
                    defaults[r.key] = json.loads(r.value_json)
                except Exception:
                    pass
            return defaults
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to load runtime settings: {exc}") from exc
        finally:
            session.close()

    def update_runtime_settings(self, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Persist updated runtime settings."""
        allowed = {
            "nlp_mode",
            "nlp_confidence_threshold",
            "low_threshold",
            "medium_threshold",
            "high_threshold",
        }
        with self.db_manager.write_lock:
            session = self.db_manager.get_session()
            try:
                for key, value in updates.items():
                    if key not in allowed:
                        continue
                    rec = session.get(SystemSettingRecord, key)
                    if rec is None:
                        rec = SystemSettingRecord(key=key, value_json=json.dumps(value))
                        session.add(rec)
                    else:
                        rec.value_json = json.dumps(value)
                session.commit()
            except SQLAlchemyError as exc:
                session.rollback()
                raise DatabaseOperationError(f"Failed to update settings: {exc}") from exc
            finally:
                session.close()
        return self.get_runtime_settings()

    def count_conversations(self) -> int:
        """Return total persisted conversations."""
        session = self.db_manager.get_session()
        try:
            return int(session.scalar(select(func.count()).select_from(ConversationRecord)) or 0)
        except SQLAlchemyError as exc:
            raise DatabaseOperationError(f"Failed to count conversations: {exc}") from exc
        finally:
            session.close()

    # ------------------------------------------------------------------
    # Mapping helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _policy_to_schema(r: PolicyRuleRecord) -> PolicyRuleSchema:
        return PolicyRuleSchema(
            rule_id=r.rule_id,
            name=r.name,
            category=ViolationCategory(r.category),
            severity=SeverityLevel(r.severity),
            weight=float(r.weight),
            speaker_scope=r.speaker_scope,
            enabled=bool(r.enabled),
            description=r.description,
            patterns=json.loads(r.patterns_json),
            safe_context_patterns=json.loads(r.safe_context_patterns_json),
            remediation=r.remediation,
        )

    @staticmethod
    def _conversation_to_summary(r: ConversationRecord) -> ConversationSummaryItem:
        return ConversationSummaryItem(
            id=r.id,
            external_id=r.external_id,
            channel=r.channel,
            agent_id=r.agent_id,
            customer_id=r.customer_id,
            status=r.status,
            risk_score=round(float(r.risk_score), 2),
            risk_level=RiskLevel(r.risk_level),
            is_safe=bool(r.is_safe),
            violation_count=int(r.violation_count),
            categories_detected=json.loads(r.categories_json),
            nlp_engine_used=r.nlp_engine_used,
            processing_time_ms=round(float(r.processing_time_ms), 2),
            is_synthetic=bool(r.is_synthetic),
            turn_count=int(r.turn_count),
            created_at=r.created_at,
        )

    @staticmethod
    def _conversation_to_response(
        r: ConversationRecord, is_duplicate: bool
    ) -> ConversationAnalysisResponse:
        turns = [
            AnalyzedTurn(
                turn_index=m.turn_index,
                speaker=SpeakerRole(m.speaker),
                text=m.text,
                normalized_text=m.normalized_text,
                is_flagged=bool(m.is_flagged),
                flagged_categories=[
                    ViolationCategory(c) for c in json.loads(m.flagged_categories_json)
                ],
            )
            for m in r.messages
        ]
        violations = [
            ViolationEvidence(
                turn_index=v.turn_index,
                speaker=SpeakerRole(v.speaker),
                category=ViolationCategory(v.category),
                severity=SeverityLevel(v.severity),
                rule_id=v.rule_id,
                detection_source=v.detection_source,
                confidence=round(float(v.confidence), 4),
                evidence=v.evidence,
                explanation=v.explanation,
                remediation=v.remediation,
                score_contribution=round(float(v.score_contribution), 2),
            )
            for v in r.violations
        ]
        categories = [ViolationCategory(c) for c in json.loads(r.categories_json)]
        return ConversationAnalysisResponse(
            id=r.id,
            external_id=r.external_id,
            content_hash=r.content_hash,
            policy_fingerprint=r.policy_fingerprint,
            channel=r.channel,
            agent_id=r.agent_id,
            customer_id=r.customer_id,
            status=r.status,
            risk_score=round(float(r.risk_score), 2),
            risk_level=RiskLevel(r.risk_level),
            is_safe=bool(r.is_safe),
            violation_count=int(r.violation_count),
            categories_detected=categories,
            summary_explanation=r.summary_explanation,
            recommended_action=r.recommended_action,
            nlp_engine_used=r.nlp_engine_used,
            processing_time_ms=round(float(r.processing_time_ms), 2),
            is_synthetic=bool(r.is_synthetic),
            is_duplicate=is_duplicate,
            turns=turns,
            violations=violations,
            metadata=json.loads(r.metadata_json),
            created_at=r.created_at,
        )
