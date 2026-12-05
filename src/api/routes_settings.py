"""System settings and engine diagnostics routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.deps import get_repository
from src.config import get_config
from src.database.repository import DatabaseOperationError, VoiceGuardRepository
from src.detection.nlp_classifier import get_nlp_classifier
from src.models.schemas import SystemSettingsSchema

router = APIRouter(prefix="/api/settings", tags=["Settings"])


def _build_settings_response(repo: VoiceGuardRepository) -> SystemSettingsSchema:
    raw = repo.get_runtime_settings()
    clf = get_nlp_classifier()
    tf_avail = clf.is_transformer_available()
    mode = str(raw.get("nlp_mode", "hybrid"))
    if mode == "rules_only":
        active_backend = "deterministic_rules_only"
    elif mode == "transformer" and tf_avail:
        active_backend = "huggingface_transformer+rules"
    else:
        active_backend = "tfidf_calibrated_logreg+rules"

    return SystemSettingsSchema(
        nlp_mode=mode,
        nlp_confidence_threshold=float(raw.get("nlp_confidence_threshold", 0.58)),
        low_threshold=float(raw.get("low_threshold", 25.0)),
        medium_threshold=float(raw.get("medium_threshold", 50.0)),
        high_threshold=float(raw.get("high_threshold", 75.0)),
        transformers_available=tf_avail,
        active_nlp_backend=active_backend,
        database_path=get_config().database_url,
        total_records_in_db=repo.count_conversations(),
    )


@router.get("", response_model=SystemSettingsSchema)
def get_settings(
    repo: VoiceGuardRepository = Depends(get_repository),
) -> SystemSettingsSchema:
    """Return current runtime configuration and engine status."""
    try:
        return _build_settings_response(repo)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.put("", response_model=SystemSettingsSchema)
def update_settings(
    payload: SystemSettingsSchema,
    repo: VoiceGuardRepository = Depends(get_repository),
) -> SystemSettingsSchema:
    """Update runtime NLP mode and risk thresholds."""
    if not (payload.low_threshold < payload.medium_threshold < payload.high_threshold):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Risk thresholds must satisfy low < medium < high.",
        )
    try:
        repo.update_runtime_settings(
            {
                "nlp_mode": payload.nlp_mode,
                "nlp_confidence_threshold": payload.nlp_confidence_threshold,
                "low_threshold": payload.low_threshold,
                "medium_threshold": payload.medium_threshold,
                "high_threshold": payload.high_threshold,
            }
        )
        return _build_settings_response(repo)
    except DatabaseOperationError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
