from __future__ import annotations
from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QSplitter, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QLabel, QLineEdit, QTextEdit,
    QDateEdit, QMessageBox, QListWidget, QListWidgetItem,
    QInputDialog
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.repositories import timeline as repo
from novelist.repositories import characters as chars_repo
from novelist.repositories import manuscript as ms_repo
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


class TimelineView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.current_event_id: int | None = None

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Дата", "Название", "Место"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.horizontalHeader().setStretchLastSection(True)

        btn_add = QPushButton("+ Событие")
        btn_add.clicked.connect(self._add_event)
        btn_del = QPushButton("Удалить событие")
        btn_del.clicked.connect(self._delete_event)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        left_layout.addLayout(row)
        left_layout.addWidget(self.table)

        self.title_edit = QLineEdit()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMinimumDate(QDate(1, 1, 1))
        self.date_edit.setMaximumDate(QDate(9999, 12, 31))
        self.desc_edit = QTextEdit()
        self.desc_edit.setPlaceholderText("Описание события…")
        self.location_edit = QLineEdit()
        self.location_edit.setPlaceholderText("ID локации (пока вручную)")

        self.participants_list = QListWidget()
        btn_add_part = QPushButton("+ Участник")
        btn_add_part.clicked.connect(self._add_participant)
        btn_del_part = QPushButton("Удалить участника")
        btn_del_part.clicked.connect(self._remove_participant)

        self.scenes_list = QListWidget()
        btn_link_scene = QPushButton("Привязать сцену…")
        btn_link_scene.clicked.connect(self._link_scene)
        btn_unlink_scene = QPushButton("Отвязать сцену")
        btn_unlink_scene.clicked.connect(self._unlink_scene)

        btn_save = QPushButton("Сохранить событие")
        btn_save.clicked.connect(self._save_event)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Название:"))
        right_layout.addWidget(self.title_edit)
        right_layout.addWidget(QLabel("Дата:"))
        right_layout.addWidget(self.date_edit)
        right_layout.addWidget(QLabel("Описание:"))
        right_layout.addWidget(self.desc_edit)
        right_layout.addWidget(QLabel("Локация (ID):"))
        right_layout.addWidget(self.location_edit)
        right_layout.addWidget(QLabel("Участники:"))
        right_layout.addWidget(self.participants_list)
        row_p = QHBoxLayout()
        row_p.addWidget(btn_add_part)
        row_p.addWidget(btn_del_part)
        right_layout.addLayout(row_p)
        right_layout.addWidget(QLabel("Сцены события:"))
        right_layout.addWidget(self.scenes_list)
        row_s = QHBoxLayout()
        row_s.addWidget(btn_link_scene)
        row_s.addWidget(btn_unlink_scene)
        right_layout.addLayout(row_s)
        right_layout.addWidget(btn_save)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([450, 750])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self._reload_table()

        install_delete_shortcut(self.table, self._delete_event)
        install_delete_shortcut(self.participants_list, self._remove_participant)
        install_delete_shortcut(self.scenes_list, self._unlink_scene)

    @staticmethod
    def _fmt(d: date) -> str:
        return d.strftime("%d.%m.%Y")

    def _reload_table(self) -> None:
        self.table.blockSignals(True)
        events = repo.list_events(self.session)
        self.table.setRowCount(len(events))
        for row, e in enumerate(events):
            self.table.setItem(row, 0, QTableWidgetItem(self._fmt(e.world_date)))
            self.table.setItem(row, 1, QTableWidgetItem(e.title))
            self.table.setItem(row, 2, QTableWidgetItem(str(e.location_id or "")))
            self.table.item(row, 0).setData(Qt.UserRole, e.id)
        self.table.blockSignals(False)

    def _on_select(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        row = items[0].row()
        event_id = self.table.item(row, 0).data(Qt.UserRole)
        self.current_event_id = event_id
        self._load_event()

    def _load_event(self) -> None:
        if self.current_event_id is None:
            return
        e = repo.get_event(self.session, self.current_event_id)
        if not e:
            return
        self.title_edit.setText(e.title or "")
        self.date_edit.setDate(QDate(e.world_date.year, e.world_date.month, e.world_date.day))
        self.desc_edit.setPlainText(e.description or "")
        self.location_edit.setText(str(e.location_id or ""))
        self._reload_participants()
        self._reload_scenes()

    def _reload_participants(self) -> None:
        self.participants_list.clear()
        if self.current_event_id is None:
            return
        for p in repo.list_participants(self.session, self.current_event_id):
            c = chars_repo.get_character(self.session, p.character_id)
            name = c.name if c else f"#{p.character_id}"
            label = f"{name} — {p.role}" if p.role else name
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, p.character_id)
            self.participants_list.addItem(item)

    def _reload_scenes(self) -> None:
        self.scenes_list.clear()
        if self.current_event_id is None:
            return
        from novelist.db.models import SceneEvent, Scene
        links = self.session.query(SceneEvent).filter_by(event_id=self.current_event_id).all()
        for link in links:
            scene = self.session.get(Scene, link.scene_id)
            if scene:
                item = QListWidgetItem(f"#{scene.id} {scene.title}")
                item.setData(Qt.UserRole, scene.id)
                self.scenes_list.addItem(item)

    def _add_event(self) -> None:
        title, ok = QInputDialog.getText(self, "Новое событие", "Название:")
        if not ok or not title.strip():
            return
        e = repo.create_event(self.session, world_date=date.today(), title=title.strip())
        self._reload_table()
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.UserRole) == e.id:
                self.table.selectRow(row)
                break

    def _delete_event(self) -> None:
        if self.current_event_id is None:
            return
        if not confirm_delete(self, "событие"):
            return
        repo.delete_event(self.session, self.current_event_id)
        self.current_event_id = None
        self.title_edit.clear()
        self.desc_edit.clear()
        self.location_edit.clear()
        self.participants_list.clear()
        self.scenes_list.clear()
        self._reload_table()

    def _save_event(self) -> None:
        if self.current_event_id is None:
            return
        qd = self.date_edit.date()
        d = date(qd.year(), qd.month(), qd.day())
        loc_text = self.location_edit.text().strip()
        loc_id = int(loc_text) if loc_text.isdigit() else None
        repo.update_event(
            self.session, self.current_event_id,
            title=self.title_edit.text().strip(),
            world_date=d,
            description=self.desc_edit.toPlainText() or None,
            location_id=loc_id,
        )
        self._reload_table()
        QMessageBox.information(self, "Сохранено", "Событие сохранено.")

    def _add_participant(self) -> None:
        if self.current_event_id is None:
            return
        characters = chars_repo.list_characters(self.session)
        if not characters:
            QMessageBox.information(self, "Нет персонажей", "Создай персонажа.")
            return
        names = [c.name for c in characters]
        name, ok = QInputDialog.getItem(self, "Участник", "Персонаж:", names, 0, False)
        if not ok or not name:
            return
        role, ok2 = QInputDialog.getText(self, "Роль", "Роль в событии (необязательно):")
        if not ok2:
            return
        c = next(x for x in characters if x.name == name)
        repo.add_participant(self.session, self.current_event_id, c.id, role.strip() or None)
        self._reload_participants()

    def _remove_participant(self) -> None:
        item = self.participants_list.currentItem()
        if item is None or self.current_event_id is None:
            return
        char_id = item.data(Qt.UserRole)
        repo.remove_participant(self.session, self.current_event_id, char_id)
        self._reload_participants()

    def _link_scene(self) -> None:
        if self.current_event_id is None:
            return
        volumes = ms_repo.load_tree(self.session)
        scenes = []
        for v in volumes:
            for p in v.parts:
                for c in p.chapters:
                    for s in c.scenes:
                        scenes.append((s.id, f"Том «{v.title}» / Гл. «{c.title}» / Сцена «{s.title}»"))
        if not scenes:
            QMessageBox.information(self, "Нет сцен", "В рукописи нет сцен.")
            return
        labels = [label for _, label in scenes]
        label, ok = QInputDialog.getItem(self, "Привязать сцену", "Сцена:", labels, 0, False)
        if not ok or not label:
            return
        scene_id = next(sid for sid, lbl in scenes if lbl == label)
        repo.link_scene_event(self.session, scene_id, self.current_event_id)
        self._reload_scenes()

    def _unlink_scene(self) -> None:
        item = self.scenes_list.currentItem()
        if item is None or self.current_event_id is None:
            return
        scene_id = item.data(Qt.UserRole)
        repo.unlink_scene_event(self.session, scene_id, self.current_event_id)
        self._reload_scenes()