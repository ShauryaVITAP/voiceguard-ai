"""Dashboard analytics, violation summaries, and CSV/JSON export routes."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from src.api.deps import get_repository
from src.database.repository import DatabaseOperationError, VoiceGuardRepository
from src.models.schemas import DashboardMetricsResponse, ReportSummaryResponse
from src.reporting.exporter import (
    build_dashboard_metrics,
    build_report_summary,
    export_conversations_csv,
    export_conversations_json,
)

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/dashboard", response_model=DashboardMetricsResponse)
def get_dashboard_metrics(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    include_synthetic: bool = Query(default=True),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> DashboardMetricsResponse:
    """Return aggregated dashboard KPIs and charts backed by persisted DB data."""
    try:
        return build_dashboard_metrics(
            repo,
            start_date=start_date,
            end_date=end_date,
            include_synthetic=include_synthetic,
        )
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/summary", response_model=ReportSummaryResponse)
def get_report_summary(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    include_synthetic: bool = Query(default=True),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> ReportSummaryResponse:
    """Return administrator safety report summary and top recurring violations."""
    try:
        return build_report_summary(
            repo,
            start_date=start_date,
            end_date=end_date,
            include_synthetic=include_synthetic,
        )
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/export/csv")
def download_csv_report(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    include_synthetic: bool = Query(default=True),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> Response:
    """Export all matching conversation safety analyses to CSV."""
    try:
        conversations = repo.list_all_for_reporting(
            start_date=start_date,
            end_date=end_date,
            include_synthetic=include_synthetic,
        )
        csv_body = export_conversations_csv(conversations)
        return Response(
            content=csv_body,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="voiceguard-safety-report.csv"'},
        )
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/export/json")
def download_json_report(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    include_synthetic: bool = Query(default=True),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> Response:
    """Export all matching conversation safety analyses to JSON."""
    try:
        conversations = repo.list_all_for_reporting(
            start_date=start_date,
            end_date=end_date,
            include_synthetic=include_synthetic,
        )
        json_body = export_conversations_json(conversations)
        return Response(
            content=json_body,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="voiceguard-safety-report.json"'},
        )
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
