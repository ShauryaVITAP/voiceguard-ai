"""Conversation analysis, ingestion (JSON/CSV/manual), and retrieval API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from src.api.deps import build_analyzer, get_repository
from src.config import get_config
from src.database.repository import DatabaseOperationError, VoiceGuardRepository
from src.models.schemas import (
    BatchUploadResponse,
    ConversationAnalysisResponse,
    ConversationInput,
    ConversationSummaryItem,
    ManualTranscriptRequest,
)
from src.preprocessing.normalizer import (
    TranscriptValidationError,
    normalize_conversation_input,
    parse_uploaded_csv,
    parse_uploaded_json,
)
from src.validation.safety_validator import InvariantViolationError

router = APIRouter(prefix="/api/conversations", tags=["Conversations"])


def _process_and_save(
    payload: ConversationInput,
    repo: VoiceGuardRepository,
) -> ConversationAnalysisResponse:
    """Check idempotency first, then analyze and persist atomically."""
    normalized = normalize_conversation_input(payload)
    policy_fp = repo.compute_policy_fingerprint()

    if not payload.force_reanalyze:
        existing = repo.find_by_content_hash(normalized.content_hash, policy_fp)
        if existing is not None:
            return existing

    analyzer = build_analyzer(repo)
    analyzed = analyzer.analyze(payload)
    return repo.save_conversation_analysis(analyzed, force_reanalyze=payload.force_reanalyze)


@router.post("/analyze", response_model=ConversationAnalysisResponse)
def analyze_conversation(
    payload: ConversationInput,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> ConversationAnalysisResponse:
    """Analyze a structured voice-agent conversation and store results."""
    try:
        return _process_and_save(payload, repo)
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvariantViolationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("/analyze-manual", response_model=ConversationAnalysisResponse)
def analyze_manual_transcript(
    payload: ManualTranscriptRequest,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> ConversationAnalysisResponse:
    """Analyze raw manual transcript text entered in the dashboard."""
    conv_input = ConversationInput(
        external_id=payload.external_id,
        channel=payload.channel,
        agent_id=payload.agent_id,
        customer_id=payload.customer_id,
        raw_transcript=payload.transcript_text,
        force_reanalyze=payload.force_reanalyze,
        metadata=payload.metadata,
    )
    try:
        return _process_and_save(conv_input, repo)
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvariantViolationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.post("/upload", response_model=BatchUploadResponse)
async def upload_conversations_file(
    file: UploadFile = File(...),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> BatchUploadResponse:
    """Ingest CSV or JSON file containing one or more voice-agent transcripts."""
    filename = (file.filename or "").lower()
    raw_bytes = await file.read()

    try:
        if filename.endswith(".json"):
            items = parse_uploaded_json(raw_bytes)
        elif filename.endswith(".csv"):
            items = parse_uploaded_csv(raw_bytes)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported file format. Please upload a .json or .csv file.",
            )
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    results: List[ConversationAnalysisResponse] = []
    errors: List[Dict[str, Any]] = []
    dup_count = 0

    for idx, item in enumerate(items):
        try:
            res = _process_and_save(item, repo)
            if res.is_duplicate:
                dup_count += 1
            results.append(res)
        except TranscriptValidationError as exc:
            errors.append({"index": idx, "external_id": item.external_id, "error": str(exc)})
        except DatabaseOperationError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    if not results and errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"All uploaded conversations failed validation: {errors[0]['error']}",
        )

    return BatchUploadResponse(
        total_submitted=len(items),
        processed_count=len(results),
        duplicate_count=dup_count,
        failed_count=len(errors),
        results=results,
        errors=errors,
    )


@router.post("/load-samples", response_model=BatchUploadResponse)
def load_sample_evaluation_suite(
    repo: VoiceGuardRepository = Depends(get_repository),
) -> BatchUploadResponse:
    """Load the curated evaluation sample suite from data/sample_conversations.json."""
    sample_path = get_config().sample_data_path
    if not sample_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Sample dataset not found at {sample_path}",
        )
    try:
        items = parse_uploaded_json(sample_path.read_bytes())
    except TranscriptValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    results: List[ConversationAnalysisResponse] = []
    dup_count = 0
    for item in items:
        try:
            res = _process_and_save(item, repo)
            if res.is_duplicate:
                dup_count += 1
            results.append(res)
        except DatabaseOperationError as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return BatchUploadResponse(
        total_submitted=len(items),
        processed_count=len(results),
        duplicate_count=dup_count,
        failed_count=0,
        results=results,
        errors=[],
    )


@router.get("", response_model=Dict[str, Any])
def list_conversations(
    search: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    include_synthetic: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    repo: VoiceGuardRepository = Depends(get_repository),
) -> Dict[str, Any]:
    """Search and filter analyzed conversations stored in the database."""
    try:
        items, total = repo.list_conversations(
            search=search,
            risk_level=risk_level,
            category=category,
            start_date=start_date,
            end_date=end_date,
            include_synthetic=include_synthetic,
            limit=limit,
            offset=offset,
        )
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": [item.model_dump(mode="json") for item in items],
        }
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/{conversation_id}", response_model=ConversationAnalysisResponse)
def get_conversation_detail(
    conversation_id: str,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> ConversationAnalysisResponse:
    """Return full transcript, flagged turns, evidence, and remediation for one conversation."""
    try:
        record = repo.get_conversation_by_id(conversation_id)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' not found.",
        )
    return record


@router.delete("/{conversation_id}", status_code=status.HTTP_200_OK)
def delete_conversation(
    conversation_id: str,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> Dict[str, Any]:
    """Delete a conversation record by ID."""
    try:
        deleted = repo.delete_conversation(conversation_id)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' not found.",
        )
    return {"deleted": True, "id": conversation_id}
