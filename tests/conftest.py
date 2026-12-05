"""Pytest fixtures providing isolated temporary SQLite databases and TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.database.repository import VoiceGuardRepository
from src.database.session import reset_db_manager
from src.main import create_app


@pytest.fixture()
def isolated_env(tmp_path):
    """Initialize a fresh temporary SQLite DB and seeded policy rules for each test."""
    db_file = tmp_path / "test_voiceguard.db"
    manager = reset_db_manager(f"sqlite:///{db_file.as_posix()}")
    repo = VoiceGuardRepository(manager)
    repo.seed_policies_from_file()
    yield manager, repo
    manager.dispose()


@pytest.fixture()
def client(isolated_env):
    """FastAPI TestClient backed by isolated temporary SQLite DB."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
