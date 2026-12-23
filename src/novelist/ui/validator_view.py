from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QListWidget,
    QListWidgetItem, QLabel
)
from PySide6.QtCore import Qt
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.services import validator


class ValidatorView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()

        self.summary = QLabel("Нажми «Проверить» — покажу проблемы.")
        btn_run = QPushButton("Проверить")
        btn_run.clicked.connect(self._run)

        self.list = QListWidget()

        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(btn_run)
        row.addWidget(self.summary, 1)
        layout.addLayout(row)
        layout.addWidget(self.list)

    def _run(self) -> None:
        self.list.clear()
        issues = validator.run_all(self.session)
        errors = sum(1 for i in issues if i.severity == "error")
        warnings = sum(1 for i in issues if i.severity == "warning")
        self.summary.setText(f"Ошибок: {errors}, предупреждений: {warnings}")

        for issue in issues:
            prefix = "⛔" if issue.severity == "error" else "⚠️"
            item = QListWidgetItem(f"{prefix} {issue.message}")
            item.setData(Qt.UserRole, (issue.target_type, issue.target_id))
            self.list.addItem(item)