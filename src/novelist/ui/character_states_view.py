from __future__ import annotations
from datetime import date
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QLabel, QDateEdit, QCheckBox, QLineEdit,
    QTextEdit, QMessageBox
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.db.models import CharacterState
from novelist.repositories import timeline as repo


class CharacterStatesView(QWidget):
    def __init__(self, character_id: int) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.character_id = character_id
        self.current_state_id: int | None = None

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Дата", "Жив", "Локация", "Статус"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self._on_select)
        self.table.horizontalHeader().setStretchLastSection(True)

        btn_add = QPushButton("+ Состояние")
        btn_add.clicked.connect(self._add_state)
        btn_del = QPushButton("Удалить состояние")
        btn_del.clicked.connect(self._delete_state)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMinimumDate(QDate(1, 1, 1))
        self.date_edit.setMaximumDate(QDate(9999, 12, 31))

        self.alive_check = QCheckBox("Жив")
        self.alive_check.setChecked(True)

        self.location_edit = QLineEdit()
        self.location_edit.setPlaceholderText("ID локации (пока вручную)")

        self.status_edit = QLineEdit()
        self.status_edit.setPlaceholderText("«ранен», «женат», …")

        self.knows_edit = QTextEdit()
        self.knows_edit.setPlaceholderText("Что знает на этот момент…")

        btn_save = QPushButton("Сохранить состояние")
        btn_save.clicked.connect(self._save_state)

        form = QWidget()
        form_layout = QVBoxLayout(form)
        form_layout.addWidget(QLabel("Дата:"))
        form_layout.addWidget(self.date_edit)
        form_layout.addWidget(self.alive_check)
        form_layout.addWidget(QLabel("Локация (ID):"))
        form_layout.addWidget(self.location_edit)
        form_layout.addWidget(QLabel("Статус:"))
        form_layout.addWidget(self.status_edit)
        form_layout.addWidget(QLabel("Что знает:"))
        form_layout.addWidget(self.knows_edit)
        form_layout.addWidget(btn_save)

        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        layout.addLayout(row)
        layout.addWidget(self.table)
        layout.addWidget(form)

        self._reload_table()

    @staticmethod
    def _fmt(d: date) -> str:
        return d.strftime("%d.%m.%Y")

    def _reload_table(self) -> None:
        self.table.blockSignals(True)
        states = repo.list_states(self.session, self.character_id)
        self.table.setRowCount(len(states))
        for row, s in enumerate(states):
            self.table.setItem(row, 0, QTableWidgetItem(self._fmt(s.world_date)))
            self.table.setItem(row, 1, QTableWidgetItem("да" if s.alive else "нет"))
            self.table.setItem(row, 2, QTableWidgetItem(str(s.location_id or "")))
            self.table.setItem(row, 3, QTableWidgetItem(s.status_text or ""))
            self.table.item(row, 0).setData(Qt.UserRole, s.id)
        self.table.blockSignals(False)

    def _on_select(self) -> None:
        items = self.table.selectedItems()
        if not items:
            return
        row = items[0].row()
        state_id = self.table.item(row, 0).data(Qt.UserRole)
        self.current_state_id = state_id
        self._load_state()

    def _load_state(self) -> None:
        if self.current_state_id is None:
            return
        s = self.session.get(CharacterState, self.current_state_id)
        if not s:
            return
        self.date_edit.setDate(QDate(s.world_date.year, s.world_date.month, s.world_date.day))
        self.alive_check.setChecked(bool(s.alive))
        self.location_edit.setText(str(s.location_id or ""))
        self.status_edit.setText(s.status_text or "")
        self.knows_edit.setPlainText(s.knows or "")

    def _add_state(self) -> None:
        s = repo.create_state(
            self.session,
            character_id=self.character_id,
            world_date=date.today(),
            alive=True,
        )
        self._reload_table()
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.UserRole) == s.id:
                self.table.selectRow(row)
                break

    def _delete_state(self) -> None:
        if self.current_state_id is None:
            return
        confirm = QMessageBox.question(self, "Удалить?", "Удалить состояние?")
        if confirm != QMessageBox.Yes:
            return
        repo.delete_state(self.session, self.current_state_id)
        self.current_state_id = None
        self._reload_table()

    def _save_state(self) -> None:
        if self.current_state_id is None:
            return
        qd = self.date_edit.date()
        d = date(qd.year(), qd.month(), qd.day())
        loc_text = self.location_edit.text().strip()
        loc_id = int(loc_text) if loc_text.isdigit() else None
        repo.update_state(
            self.session, self.current_state_id,
            world_date=d,
            alive=self.alive_check.isChecked(),
            location_id=loc_id,
            status_text=self.status_edit.text().strip() or None,
            knows=self.knows_edit.toPlainText() or None,
        )
        self._reload_table()
        QMessageBox.information(self, "Сохранено", "Состояние сохранено.")