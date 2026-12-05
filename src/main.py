"""FastAPI entrypoint for VoiceGuard AI."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api import (
    routes_benchmark,
    routes_conversations,
    routes_policies,
    routes_reports,
    routes_settings,
)
from src.config import BASE_DIR, get_config
from src.database.repository import VoiceGuardRepository
from src.database.session import get_db_manager
from src.detection.nlp_classifier import get_nlp_classifier


def initialize_application_state() -> None:
    """Ensure DB tables exist, default policies are seeded, and NLP model is warmed."""
    manager = get_db_manager()
    manager.create_tables()
    repo = VoiceGuardRepository(manager)
    repo.seed_policies_from_file()
    # Warm deterministic NLP baseline classifier at startup
    get_nlp_classifier()

    # Optional sample auto-seed for one-command demo evaluation
    if os.getenv("VOICEGUARD_SEED_SAMPLES", "0") == "1" and repo.count_conversations() == 0:
        sample_path = get_config().sample_data_path
        if sample_path.exists():
            from src.api.routes_conversations import _process_and_save
            from src.preprocessing.normalizer import parse_uploaded_json

            for item in parse_uploaded_json(sample_path.read_bytes()):
                _process_and_save(item, repo)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_application_state()
    yield


def create_app() -> FastAPI:
    """Create configured FastAPI application instance."""
    config = get_config()
    app = FastAPI(
        title=config.app_name,
        version=config.app_version,
        description="Intelligent Voice Agent Safety & Compliance Monitoring Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(routes_conversations.router)
    app.include_router(routes_policies.router)
    app.include_router(routes_reports.router)
    app.include_router(routes_benchmark.router)
    app.include_router(routes_settings.router)

    @app.get("/api/health", tags=["Health"])
    def health_check() -> Dict[str, Any]:
        return {
            "status": "ok",
            "service": config.app_name,
            "version": config.app_version,
        }

    # Serve production frontend build if present
    frontend_dist = BASE_DIR / "frontend" / "dist"
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            target = frontend_dist / full_path
            if full_path and target.exists() and target.is_file():
                return FileResponse(str(target))
            return FileResponse(str(frontend_dist / "index.html"))

    return app


app = create_app()
