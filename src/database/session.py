"""SQLAlchemy engine and session management with SQLite WAL concurrency tuning."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_config
from src.models.db_models import Base


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Enable WAL mode, foreign keys, and busy timeout for concurrent SQLite access."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA busy_timeout=30000;")
    try:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
    except Exception:
        # In-memory SQLite does not support WAL; ignore gracefully.
        pass
    cursor.close()


class DatabaseManager:
    """Manages SQLAlchemy engine, sessions, and thread-safe write serialization."""

    def __init__(self, database_url: str | None = None) -> None:
        config = get_config()
        self.database_url = database_url or config.database_url
        if self.database_url.startswith("sqlite:///") and ":memory:" not in self.database_url:
            db_path = Path(self.database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)

        connect_args = {"check_same_thread": False} if self.database_url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(
            self.database_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            future=True,
        )
        if self.database_url.startswith("sqlite"):
            event.listen(self.engine, "connect", _configure_sqlite_pragmas)

        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        self.write_lock = threading.Lock()

    def create_tables(self) -> None:
        """Create all ORM tables if they do not exist."""
        Base.metadata.create_all(bind=self.engine)

    def get_session(self) -> Session:
        """Create a new SQLAlchemy Session."""
        return self.SessionLocal()

    def dispose(self) -> None:
        """Dispose engine connection pool."""
        self.engine.dispose()


_default_db_manager: DatabaseManager | None = None
_manager_lock = threading.Lock()


def get_db_manager() -> DatabaseManager:
    """Return singleton DatabaseManager for default runtime."""
    global _default_db_manager
    with _manager_lock:
        if _default_db_manager is None:
            _default_db_manager = DatabaseManager()
            _default_db_manager.create_tables()
        return _default_db_manager


def reset_db_manager(database_url: str | None = None) -> DatabaseManager:
    """Replace singleton DatabaseManager (used in tests or reconfig)."""
    global _default_db_manager
    with _manager_lock:
        if _default_db_manager is not None:
            _default_db_manager.dispose()
        _default_db_manager = DatabaseManager(database_url=database_url)
        _default_db_manager.create_tables()
        return _default_db_manager


def get_db_session() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    manager = get_db_manager()
    session = manager.get_session()
    try:
        yield session
    finally:
        session.close()
