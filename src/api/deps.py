"""Shared API dependency helpers for repository and analyzer construction."""

from __future__ import annotations

from src.database.repository import VoiceGuardRepository
from src.database.session import get_db_manager
from src.detection.analyzer import ConversationAnalyzer


def get_repository() -> VoiceGuardRepository:
    """Return repository bound to the active DatabaseManager."""
    return VoiceGuardRepository(get_db_manager())


def build_analyzer(repo: VoiceGuardRepository) -> ConversationAnalyzer:
    """Construct ConversationAnalyzer using current persisted rules and settings."""
    rules = repo.list_policies(enabled_only=True)
    policy_fp = repo.compute_policy_fingerprint()
    settings = repo.get_runtime_settings()
    return ConversationAnalyzer(
        rules=rules,
        policy_fingerprint=policy_fp,
        nlp_mode=str(settings.get("nlp_mode", "hybrid")),
        nlp_threshold=float(settings.get("nlp_confidence_threshold", 0.58)),
        low_threshold=float(settings.get("low_threshold", 25.0)),
        medium_threshold=float(settings.get("medium_threshold", 50.0)),
        high_threshold=float(settings.get("high_threshold", 75.0)),
    )
