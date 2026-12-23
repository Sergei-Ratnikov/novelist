from __future__ import annotations
from datetime import date
from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QDateEdit, QPushButton, QCheckBox
)


class OptionalDateEdit(QWidget):
    """Дата с чекбоксом «указать» + календарь с выбором года.
    Формат: дд.мм.гггг. Позволяет очистить значение."""

    changed = Signal()

    def __init__(self, with_checkbox: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._with_checkbox = with_checkbox

        self.check = QCheckBox("Указать дату")
        self.check.setVisible(with_checkbox)
        self.check.toggled.connect(self._on_check)

        self.edit = QDateEdit()
        self.edit.setCalendarPopup(True)
        self.edit.setDisplayFormat("dd.MM.yyyy")
        self.edit.setDate(QDate.currentDate())
        self.edit.setMinimumDate(QDate(1, 1, 1))
        self.edit.setMaximumDate(QDate(9999, 12, 31))
        self.edit.dateChanged.connect(lambda _: self.changed.emit())

        self.clear_btn = QPushButton("×")
        self.clear_btn.setFixedWidth(24)
        self.clear_btn.setToolTip("Очистить дату")
        self.clear_btn.clicked.connect(self.clear)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if with_checkbox:
            layout.addWidget(self.check)
        layout.addWidget(self.edit)
        layout.addWidget(self.clear_btn)
        layout.addStretch()

        if with_checkbox:
            self.edit.setEnabled(False)

    def _on_check(self, checked: bool) -> None:
        self.edit.setEnabled(checked)
        if checked:
            self.changed.emit()

    def get_date(self) -> date | None:
        if self._with_checkbox and not self.check.isChecked():
            return None
        qd = self.edit.date()
        return date(qd.year(), qd.month(), qd.day())

    def set_date(self, value: date | None) -> None:
        if value is None:
            if self._with_checkbox:
                self.check.setChecked(False)
            self.edit.setDate(QDate.currentDate())
            return
        if self._with_checkbox:
            self.check.setChecked(True)
        self.edit.setDate(QDate(value.year, value.month, value.day))

    def clear(self) -> None:
        if self._with_checkbox:
            self.check.setChecked(False)
        else:
            self.edit.setDate(QDate.currentDate())
        self.changed.emit()