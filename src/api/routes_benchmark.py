"""Simulated 100k-scale benchmarking API routes."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.deps import get_repository
from src.database.repository import DatabaseOperationError, VoiceGuardRepository
from src.models.schemas import BenchmarkRequest, BenchmarkResponse
from src.monitoring.benchmark import run_scale_benchmark

router = APIRouter(prefix="/api/benchmarks", tags=["Benchmarks"])


@router.post("/run", response_model=BenchmarkResponse)
def execute_benchmark(
    request: BenchmarkRequest,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> BenchmarkResponse:
    """Run live simulated workload benchmark and record throughput, latency, and memory."""
    try:
        return run_scale_benchmark(repo, request)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/history", response_model=List[BenchmarkResponse])
def get_benchmark_history(
    limit: int = Query(default=20, ge=1, le=100),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> List[BenchmarkResponse]:
    """Return historical simulated benchmark runs."""
    try:
        return repo.list_benchmark_runs(limit=limit)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
