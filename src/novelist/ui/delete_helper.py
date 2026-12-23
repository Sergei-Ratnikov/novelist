from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget


def confirm_delete(parent: QWidget, what: str = "элемент") -> bool:
    """Показывает подтверждение удаления. Возвращает True, если пользователь согласен."""
    result = QMessageBox.question(
        parent,
        "Удалить?",
        f"Удалить {what}?",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    return result == QMessageBox.Yes


def install_delete_shortcut(widget, callback) -> None:
    """Подключает клавишу Delete к callback на виджете."""
    from PySide6.QtGui import QShortcut, QKeySequence
    shortcut = QShortcut(QKeySequence(Qt.Key_Delete), widget)
    shortcut.setContext(Qt.WidgetWithChildrenShortcut)
    shortcut.activated.connect(callback)
    widget._delete_shortcut = shortcut  # чтобы не собрался GC