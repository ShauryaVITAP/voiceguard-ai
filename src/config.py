"""Application configuration for VoiceGuard AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class AppConfig:
    """Immutable runtime configuration loaded from environment variables."""

    app_name: str = "VoiceGuard AI"
    app_version: str = "1.0.0"
    database_url: str = os.getenv(
        "VOICEGUARD_DATABASE_URL",
        f"sqlite:///{(DATA_DIR / 'voiceguard.db').as_posix()}",
    )
    policies_path: Path = Path(
        os.getenv("VOICEGUARD_POLICIES_PATH", str(DATA_DIR / "policies.json"))
    )
    sample_data_path: Path = Path(
        os.getenv("VOICEGUARD_SAMPLE_DATA_PATH", str(DATA_DIR / "sample_conversations.json"))
    )
    nlp_mode: str = os.getenv("VOICEGUARD_NLP_MODE", "hybrid")  # hybrid | rules_only | transformer
    hf_model_name: str = os.getenv(
        "VOICEGUARD_HF_MODEL",
        "MoritzLaurer/DeBERTa-v3-small-mnli-fever-anli-ling-wanli",
    )
    nlp_confidence_threshold: float = float(os.getenv("VOICEGUARD_NLP_THRESHOLD", "0.58"))
    max_transcript_chars: int = int(os.getenv("VOICEGUARD_MAX_TRANSCRIPT_CHARS", "200000"))
    max_turns_per_conversation: int = int(os.getenv("VOICEGUARD_MAX_TURNS", "1000"))
    daily_target_calls: int = 100_000


def get_config() -> AppConfig:
    """Return current configuration."""
    return AppConfig()
