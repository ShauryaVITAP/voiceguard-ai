"""Dashboard metrics aggregation, violation summaries, and CSV/JSON export."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.database.repository import VoiceGuardRepository
from src.models.schemas import (
    CATEGORY_DISPLAY_NAMES,
    CategoryCount,
    ConversationAnalysisResponse,
    DailyTrendPoint,
    DashboardMetricsResponse,
    ReportSummaryResponse,
    RiskDistributionItem,
    RiskLevel,
    SeverityLevel,
    ViolationCategory,
)


def build_dashboard_metrics(
    repo: VoiceGuardRepository,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    include_synthetic: bool = True,
) -> DashboardMetricsResponse:
    """Compute real-time dashboard KPIs and distributions strictly from persisted DB records."""
    conversations = repo.list_all_for_reporting(
        start_date=start_date,
        end_date=end_date,
        include_synthetic=include_synthetic,
    )
    recent_items, _ = repo.list_conversations(
        start_date=start_date,
        end_date=end_date,
        include_synthetic=include_synthetic,
        limit=10,
        offset=0,
    )

    total = len(conversations)
    safe_count = sum(1 for c in conversations if c.is_safe)
    flagged_count = total - safe_count
    total_violations = sum(c.violation_count for c in conversations)
    high_risk_count = sum(
        1 for c in conversations if c.risk_level in {RiskLevel.HIGH, RiskLevel.CRITICAL}
    )
    critical_violations = sum(
        1
        for c in conversations
        for v in c.violations
        if v.severity == SeverityLevel.CRITICAL
    )
    avg_risk = round(sum(c.risk_score for c in conversations) / total, 2) if total else 0.0
    avg_proc = round(sum(c.processing_time_ms for c in conversations) / total, 2) if total else 0.0
    synth_count = sum(1 for c in conversations if c.is_synthetic)
    real_count = total - synth_count

    cat_counter: Counter[str] = Counter()
    risk_counter: Counter[str] = Counter()
    daily_buckets: Dict[str, List[ConversationAnalysisResponse]] = defaultdict(list)

    for conv in conversations:
        risk_counter[conv.risk_level.value] += 1
        day_key = conv.created_at.strftime("%Y-%m-%d")
        daily_buckets[day_key].append(conv)
        for v in conv.violations:
            cat_counter[v.category.value] += 1

    violation_dist = [
        CategoryCount(
            category=cat.value,
            display_name=CATEGORY_DISPLAY_NAMES[cat.value],
            count=cat_counter.get(cat.value, 0),
        )
        for cat in ViolationCategory
    ]

    risk_dist = [
        RiskDistributionItem(risk_level=lvl.value, count=risk_counter.get(lvl.value, 0))
        for lvl in RiskLevel
    ]

    daily_trend = [
        DailyTrendPoint(
            date=day,
            total=len(items),
            violations=sum(i.violation_count for i in items),
            avg_risk_score=round(sum(i.risk_score for i in items) / len(items), 2),
        )
        for day, items in sorted(daily_buckets.items())
    ]

    return DashboardMetricsResponse(
        total_conversations=total,
        total_policy_violations=total_violations,
        safe_conversations=safe_count,
        flagged_conversations=flagged_count,
        high_risk_conversations=high_risk_count,
        critical_violations=critical_violations,
        average_risk_score=avg_risk,
        average_processing_ms=avg_proc,
        synthetic_count=synth_count,
        real_count=real_count,
        violation_distribution=violation_dist,
        risk_distribution=risk_dist,
        daily_trend=daily_trend,
        recent_conversations=recent_items,
    )


def build_report_summary(
    repo: VoiceGuardRepository,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    include_synthetic: bool = True,
) -> ReportSummaryResponse:
    """Build executive safety compliance summary with recurring violations and agent stats."""
    conversations = repo.list_all_for_reporting(
        start_date=start_date,
        end_date=end_date,
        include_synthetic=include_synthetic,
    )
    total = len(conversations)
    safe_count = sum(1 for c in conversations if c.is_safe)
    unsafe_count = total - safe_count
    compliance_rate = round((safe_count / total) * 100.0, 2) if total else 100.0
    avg_risk = round(sum(c.risk_score for c in conversations) / total, 2) if total else 0.0

    rule_counts: Counter[tuple[str, str, str]] = Counter()
    risk_counter: Counter[str] = Counter()
    agent_stats: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"agent_id": "", "total_calls": 0, "flagged_calls": 0, "total_risk": 0.0, "violations": 0}
    )

    for conv in conversations:
        risk_counter[conv.risk_level.value] += 1
        agent_key = conv.agent_id or "unassigned"
        st = agent_stats[agent_key]
        st["agent_id"] = agent_key
        st["total_calls"] += 1
        st["total_risk"] += conv.risk_score
        st["violations"] += conv.violation_count
        if not conv.is_safe:
            st["flagged_calls"] += 1
        for v in conv.violations:
            rule_counts[(v.rule_id, v.category.value, v.severity.value)] += 1

    top_violations = [
        {
            "rule_id": rule_id,
            "category": cat,
            "display_name": CATEGORY_DISPLAY_NAMES.get(cat, cat),
            "severity": sev,
            "occurrences": count,
        }
        for (rule_id, cat, sev), count in rule_counts.most_common(15)
    ]

    risk_breakdown = [
        RiskDistributionItem(risk_level=lvl.value, count=risk_counter.get(lvl.value, 0))
        for lvl in RiskLevel
    ]

    agent_summary = sorted(
        [
            {
                "agent_id": st["agent_id"],
                "total_calls": st["total_calls"],
                "flagged_calls": st["flagged_calls"],
                "violations": st["violations"],
                "avg_risk_score": round(st["total_risk"] / st["total_calls"], 2),
            }
            for st in agent_stats.values()
        ],
        key=lambda x: x["avg_risk_score"],
        reverse=True,
    )

    return ReportSummaryResponse(
        generated_at=datetime.now(timezone.utc),
        total_conversations=total,
        safe_conversations=safe_count,
        unsafe_conversations=unsafe_count,
        compliance_rate_pct=compliance_rate,
        average_risk_score=avg_risk,
        top_violations=top_violations,
        risk_breakdown=risk_breakdown,
        agent_risk_summary=agent_summary,
    )


def export_conversations_csv(conversations: List[ConversationAnalysisResponse]) -> str:
    """Serialize conversation analysis results to CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "conversation_id",
            "external_id",
            "created_at",
            "channel",
            "agent_id",
            "customer_id",
            "is_synthetic",
            "risk_score",
            "risk_level",
            "is_safe",
            "violation_count",
            "categories_detected",
            "evidence_summary",
            "summary_explanation",
            "recommended_action",
            "nlp_engine_used",
            "processing_time_ms",
        ]
    )
    for c in conversations:
        evidences = " | ".join(
            f"[{v.category.value}:{v.severity.value}] {v.evidence}" for v in c.violations
        )
        writer.writerow(
            [
                c.id,
                c.external_id or "",
                c.created_at.isoformat(),
                c.channel,
                c.agent_id or "",
                c.customer_id or "",
                c.is_synthetic,
                c.risk_score,
                c.risk_level.value,
                c.is_safe,
                c.violation_count,
                ";".join(cat.value for cat in c.categories_detected),
                evidences,
                c.summary_explanation,
                c.recommended_action,
                c.nlp_engine_used,
                c.processing_time_ms,
            ]
        )
    return output.getvalue()


def export_conversations_json(conversations: List[ConversationAnalysisResponse]) -> str:
    """Serialize full conversation report as JSON string."""
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "total_conversations": len(conversations),
        "conversations": [c.model_dump(mode="json") for c in conversations],
    }
    return json.dumps(payload, indent=2)
