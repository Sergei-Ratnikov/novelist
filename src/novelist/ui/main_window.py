from __future__ import annotations
import os
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QMainWindow, QTabWidget, QMessageBox, QInputDialog, QFileDialog
)

from novelist.db.base import Base
from novelist.db.engine import (
    PROJECTS_DIR, set_database, current_project_folder
)
from novelist.services.project_archive import (
    export_archive, import_archive, _safe_folder_name
)
from novelist.ui.manuscript_view import ManuscriptView
from novelist.ui.characters_view import CharactersView
from novelist.ui.timeline_view import TimelineView
from novelist.ui.draft_view import DraftView
from novelist.ui.validator_view import ValidatorView
from novelist.ui.relations_graph_view import RelationsGraphView
from novelist.ui.geography_graph_view import GeographyGraphView
from novelist.ui.lore_view import LoreView
from novelist.ui.search_view import SearchView


MAX_RECENT = 10


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.resize(1300, 850)
        self.settings = QSettings("novelist", "novelist")

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.setCentralWidget(self.tabs)

        self.manuscript_view: ManuscriptView | None = None
        self.characters_view: CharactersView | None = None
        self.recent_menu = None

        self._setup_menu()
        self._rebuild_tabs()
        self._update_title()

        folder = current_project_folder()
        if folder is not None:
            self._add_recent(folder)
        self._rebuild_recent_menu()

    # ---------- Меню ----------
    def _setup_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("Файл")
        file_menu.addAction("Новый проект…", self._new_project)
        file_menu.addAction("Открыть проект…", self._open_project)
        self.recent_menu = file_menu.addMenu("Последние проекты")
        file_menu.addSeparator()
        file_menu.addAction("Экспортировать архив…", self._export_archive)
        file_menu.addAction("Импортировать архив…", self._import_archive)
        file_menu.addAction("Папка проектов по умолчанию", self._open_projects_folder)
        file_menu.addSeparator()
        file_menu.addAction("Выход", self.close)

        word_menu = menubar.addMenu("Word")
        word_menu.addAction("Импортировать из Word…", self._word_import)
        word_menu.addAction("Экспортировать в Word (по томам)…", self._word_export)

    # ---------- Word ----------
    def _word_import(self) -> None:
        if self.manuscript_view is None:
            return
        self.tabs.setCurrentWidget(self.manuscript_view)
        self.manuscript_view.import_from_word()

    def _word_export(self) -> None:
        if self.manuscript_view is None:
            return
        self.tabs.setCurrentWidget(self.manuscript_view)
        self.manuscript_view.export_to_word()

    # ---------- Пересоздание вкладок ----------
    def _rebuild_tabs(self) -> None:
        while self.tabs.count():
            w = self.tabs.widget(0)
            session = getattr(w, "session", None)
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass
            self.tabs.removeTab(0)
            w.deleteLater()

        self.manuscript_view = ManuscriptView()
        self.characters_view = CharactersView()

        self.tabs.addTab(self.manuscript_view, "Рукопись")
        self.tabs.addTab(self.characters_view, "Персонажи")
        self.tabs.addTab(TimelineView(), "Хронология")
        self.tabs.addTab(DraftView(), "Черновик")
        self.tabs.addTab(RelationsGraphView(), "Отношения")
        self.tabs.addTab(GeographyGraphView(), "География")
        self.tabs.addTab(LoreView(), "Вики")
        self.tabs.addTab(SearchView(), "Поиск")
        self.tabs.addTab(ValidatorView(), "Проверки")

        self.characters_view.line_double_clicked.connect(self._open_line_in_scene)

    def _update_title(self) -> None:
        folder = current_project_folder()
        name = folder.name if folder else "—"
        self.setWindowTitle(f"Novelist — {name}")

    # ---------- Открыть реплику в сцене ----------
    def _open_line_in_scene(self, line_id: int) -> None:
        from novelist.db.engine import SessionLocal
        from novelist.db.models import Line

        session = SessionLocal()
        try:
            line = session.get(Line, line_id)
            if not line or line.scene_id is None:
                return
            scene_id = line.scene_id
            needle = line.text
        finally:
            session.close()

        self.tabs.setCurrentWidget(self.manuscript_view)
        self.manuscript_view.open_scene_and_highlight(scene_id, needle)

    # ---------- Список последних проектов ----------
    def _recent_list(self) -> list[str]:
        raw = self.settings.value("recent_projects", [])
        if isinstance(raw, str):
            return [raw] if raw else []
        if isinstance(raw, list):
            return [str(x) for x in raw if x]
        return []

    def _recent_save(self, items: list[str]) -> None:
        self.settings.setValue("recent_projects", items)

    def _add_recent(self, folder: Path) -> None:
        path = str(folder)
        items = self._recent_list()
        if path in items:
            items.remove(path)
        items.insert(0, path)
        self._recent_save(items[:MAX_RECENT])

    def _rebuild_recent_menu(self) -> None:
        if self.recent_menu is None:
            return
        self.recent_menu.clear()
        items = self._recent_list()
        if not items:
            act = self.recent_menu.addAction("(пусто)")
            act.setEnabled(False)
            return
        for path in items:
            folder = Path(path)
            exists = folder.exists() and (folder / "novel.db").exists()
            label = folder.name if exists else f"{folder.name} (не найден)"
            act = self.recent_menu.addAction(label)
            act.setEnabled(exists)
            act.triggered.connect(
                lambda checked=False, p=path: self._open_project_path(Path(p))
            )

    # ---------- Проекты ----------
    def _save_last_project(self, folder: Path) -> None:
        self.settings.setValue("last_project_folder", str(folder))

    def _new_project(self) -> None:
        name, ok = QInputDialog.getText(self, "Новый проект", "Название книги:")
        if not ok or not name.strip():
            return
        name = name.strip()

        parent = QFileDialog.getExistingDirectory(
            self, "Где создать проект", str(PROJECTS_DIR)
        )
        if not parent:
            return

        folder = Path(parent) / _safe_folder_name(name)
        if folder.exists() and (folder / "novel.db").exists():
            QMessageBox.warning(
                self, "Уже существует",
                f"Проект «{folder.name}» уже есть в:\n{folder}"
            )
            return
        folder.mkdir(parents=True, exist_ok=True)
        self._switch_project(folder, create_tables=True)

    def _open_project(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Открыть проект", str(PROJECTS_DIR),
            "Проект Novelist (novel.db);;Базы SQLite (*.db);;Все файлы (*)"
        )
        if not path:
            return
        self._open_project_path(Path(path))

    def _open_project_path(self, db_path: Path) -> None:
        if db_path.is_dir():
            db_path = db_path / "novel.db"
        if not db_path.exists():
            QMessageBox.warning(
                self, "Не найдено", f"Файл проекта не найден:\n{db_path}"
            )
            return
        folder = db_path.parent
        self._switch_project(folder, create_tables=False)

    def _switch_project(self, folder: Path, create_tables: bool) -> None:
        while self.tabs.count():
            w = self.tabs.widget(0)
            session = getattr(w, "session", None)
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass
            self.tabs.removeTab(0)
            w.deleteLater()

        eng = set_database(folder / "novel.db")
        # ВСЕГДА гарантируем наличие таблиц — create_all идемпотентен
        Base.metadata.create_all(eng)

        self.settings.remove("last_scene_id")
        self._save_last_project(folder)
        self._add_recent(folder)
        self._rebuild_tabs()
        self._update_title()
        self._rebuild_recent_menu()

    def _open_projects_folder(self) -> None:
        try:
            os.startfile(str(PROJECTS_DIR))
        except Exception as e:
            QMessageBox.information(
                self, "Папка проектов по умолчанию",
                f"Путь: {PROJECTS_DIR}\n\n{e}"
            )

    # ---------- Архивы ----------
    def _export_archive(self) -> None:
        folder = current_project_folder()
        if folder is None:
            QMessageBox.information(self, "Нет проекта", "Нечего экспортировать.")
            return
        default_name = f"{folder.name}.novelist"
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспортировать архив", default_name,
            "Архив Novelist (*.novelist);;Zip-архив (*.zip)"
        )
        if not path:
            return
        try:
            export_archive(folder, Path(path))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))
            return
        QMessageBox.information(self, "Готово", f"Архив создан:\n{path}")

    def _import_archive(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Импортировать архив", "",
            "Архив Novelist (*.novelist *.zip)"
        )
        if not path:
            return
        parent = QFileDialog.getExistingDirectory(
            self, "Куда распаковать проект", str(PROJECTS_DIR)
        )
        if not parent:
            return
        try:
            folder = import_archive(Path(path), base_dir=Path(parent))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка импорта", str(e))
            return
        QMessageBox.information(
            self, "Импорт завершён",
            f"Проект распакован:\n{folder}"
        )
        self._switch_project(folder, create_tables=False)