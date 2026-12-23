import shutil
import sys
from pathlib import Path
from PySide6.QtCore import QSettings
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from novelist.db.base import Base
from novelist.db.engine import (
    LEGACY_DATA_DIR, PROJECTS_DIR, list_projects, set_database
)
from novelist.db import models  # noqa: F401
from novelist.ui.main_window import MainWindow


def _resource_path(rel: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / rel
    return Path(__file__).resolve().parents[2] / rel


def _recent_list(settings: QSettings) -> list[str]:
    raw = settings.value("recent_projects", [])
    if isinstance(raw, str):
        return [raw] if raw else []
    if isinstance(raw, list):
        return [str(x) for x in raw if x]
    return []


def _open_or_create(db_path: Path) -> None:
    """Открывает БД и гарантирует, что все таблицы существуют."""
    eng = set_database(db_path)
    Base.metadata.create_all(eng)


def _ensure_initial_project() -> None:
    settings = QSettings("novelist", "novelist")

    last = settings.value("last_project_folder")
    if last:
        folder = Path(last)
        if folder.exists() and (folder / "novel.db").exists():
            _open_or_create(folder / "novel.db")
            return

    for p in _recent_list(settings):
        folder = Path(p)
        if folder.exists() and (folder / "novel.db").exists():
            _open_or_create(folder / "novel.db")
            return

    projects = list_projects()
    if projects:
        _open_or_create(projects[0] / "novel.db")
        return

    default_folder = PROJECTS_DIR / "Мой роман"
    default_folder.mkdir(exist_ok=True)
    if LEGACY_DATA_DIR is not None:
        legacy = LEGACY_DATA_DIR / "novel.db"
        if legacy.exists():
            shutil.move(str(legacy), str(default_folder / "novel.db"))
    _open_or_create(default_folder / "novel.db")
    settings.setValue("last_project_folder", str(default_folder))


def run() -> int:
    _ensure_initial_project()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    icon_path = _resource_path("assets/icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.show()
    return app.exec()