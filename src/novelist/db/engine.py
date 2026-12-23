from __future__ import annotations
import sys
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _default_projects_dir() -> Path:
    if _is_frozen():
        docs = Path.home() / "Documents"
        if not docs.exists():
            docs = Path.home()
        return docs / "Novelist"
    return Path(__file__).resolve().parents[3] / "projects"


PROJECTS_DIR = _default_projects_dir()
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

LEGACY_DATA_DIR = None if _is_frozen() else (
    Path(__file__).resolve().parents[3] / "data"
)

DB_PATH: Path | None = None
engine = None

SessionLocal = sessionmaker(autoflush=False, expire_on_commit=False)


def set_database(db_path: Path):
    """Переключает движок на указанный файл БД. Возвращает новый engine."""
    global DB_PATH, engine
    if engine is not None:
        engine.dispose()
    DB_PATH = db_path
    engine = create_engine(f"sqlite:///{db_path}", echo=False, future=True)
    SessionLocal.configure(bind=engine)
    return engine


def get_engine():
    return engine


def list_projects() -> list[Path]:
    return sorted(
        p for p in PROJECTS_DIR.iterdir()
        if p.is_dir() and (p / "novel.db").exists()
    )


def current_project_folder() -> Path | None:
    if DB_PATH is None:
        return None
    return DB_PATH.parent