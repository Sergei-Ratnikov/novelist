from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QSplitter, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QLineEdit, QTextEdit,
    QComboBox, QMessageBox, QInputDialog
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.repositories import draft as repo
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


KINDS = [
    ("trope", "троп"),
    ("dialogue", "диалог"),
    ("location", "локация"),
    ("conflict", "конфликт"),
    ("name", "имя"),
    ("artifact", "артефакт"),
    ("other", "другое"),
]
KIND_LABELS = dict(KINDS)

STATUSES = [
    ("idea", "идея"),
    ("approved", "утверждено"),
    ("used", "использовано"),
    ("archived", "архив"),
]
STATUS_LABELS = dict(STATUSES)

USAGE_TARGETS = [
    ("scene", "сцена"),
    ("character", "персонаж"),
    ("location", "локация"),
    ("document", "документ"),
]
USAGE_TARGET_LABELS = dict(USAGE_TARGETS)


class DraftView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.current_id: int | None = None

        self.kind_filter = QComboBox()
        self.kind_filter.addItem("Все", None)
        for k_val, k_lbl in KINDS:
            self.kind_filter.addItem(k_lbl, k_val)
        self.kind_filter.currentIndexChanged.connect(self._reload_list)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по названию…")
        self.search.textChanged.connect(self._filter_list)

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_select)

        btn_add = QPushButton("+ Сущность")
        btn_add.clicked.connect(self._add_entity)
        btn_del = QPushButton("Удалить")
        btn_del.clicked.connect(self._delete_entity)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.kind_filter)
        left_layout.addWidget(self.search)
        left_layout.addWidget(self.list)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        left_layout.addLayout(row)

        self.title_edit = QLineEdit()
        self.kind_edit = QComboBox()
        for k_val, k_lbl in KINDS:
            self.kind_edit.addItem(k_lbl, k_val)
        self.status_edit = QComboBox()
        for s_val, s_lbl in STATUSES:
            self.status_edit.addItem(s_lbl, s_val)
        self.body_edit = QTextEdit()
        self.body_edit.setPlaceholderText("Описание / содержимое (Markdown)")
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Заметки…")

        self.usages_list = QListWidget()
        btn_add_usage = QPushButton("+ Использование")
        btn_add_usage.clicked.connect(self._add_usage)
        btn_del_usage = QPushButton("Удалить использование")
        btn_del_usage.clicked.connect(self._remove_usage)

        self.usage_label = QLabel("Использований: 0")

        btn_save = QPushButton("Сохранить")
        btn_save.clicked.connect(self._save)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Название:"))
        right_layout.addWidget(self.title_edit)
        right_layout.addWidget(QLabel("Тип:"))
        right_layout.addWidget(self.kind_edit)
        right_layout.addWidget(QLabel("Статус:"))
        right_layout.addWidget(self.status_edit)
        right_layout.addWidget(QLabel("Содержимое:"))
        right_layout.addWidget(self.body_edit)
        right_layout.addWidget(QLabel("Заметки:"))
        right_layout.addWidget(self.notes_edit)
        right_layout.addWidget(self.usage_label)
        right_layout.addWidget(self.usages_list)
        row_u = QHBoxLayout()
        row_u.addWidget(btn_add_usage)
        row_u.addWidget(btn_del_usage)
        right_layout.addLayout(row_u)
        right_layout.addWidget(btn_save)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([350, 850])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self._reload_list()

        install_delete_shortcut(self.list, self._delete_entity)
        install_delete_shortcut(self.usages_list, self._remove_usage)

    def _reload_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        kind = self.kind_filter.currentData()
        for e in repo.list_entities(self.session, kind=kind):
            count = repo.usage_count(self.session, e.id)
            kind_label = KIND_LABELS.get(e.kind, e.kind)
            item = QListWidgetItem(f"[{kind_label}] {e.title} ({count})")
            item.setData(Qt.UserRole, e.id)
            self.list.addItem(item)
        self.list.blockSignals(False)

    def _filter_list(self, text: str) -> None:
        text = text.lower().strip()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(text) and text not in item.text().lower())

    def _on_select(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None:
            return
        self.current_id = current.data(Qt.UserRole)
        self._load_entity()

    def _load_entity(self) -> None:
        if self.current_id is None:
            return
        e = repo.get_entity(self.session, self.current_id)
        if not e:
            return
        self.title_edit.setText(e.title or "")
        idx = self.kind_edit.findData(e.kind)
        if idx >= 0:
            self.kind_edit.setCurrentIndex(idx)
        idx = self.status_edit.findData(e.status)
        if idx >= 0:
            self.status_edit.setCurrentIndex(idx)
        self.body_edit.setPlainText(e.body_md or "")
        self.notes_edit.setPlainText(e.notes or "")
        self._reload_usages()

    def _reload_usages(self) -> None:
        self.usages_list.clear()
        if self.current_id is None:
            return
        usages = repo.list_usages(self.session, self.current_id)
        self.usage_label.setText(f"Использований: {len(usages)}")
        for u in usages:
            target_label = USAGE_TARGET_LABELS.get(u.target_type, u.target_type)
            label = f"{target_label} #{u.target_id}"
            if u.context:
                label += f" — {u.context}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, u.id)
            self.usages_list.addItem(item)

    def _add_entity(self) -> None:
        title, ok = QInputDialog.getText(self, "Новая сущность", "Название:")
        if not ok or not title.strip():
            return
        kind = self.kind_filter.currentData() or "other"
        dups = repo.find_duplicates(self.session, kind, title.strip())
        if dups:
            kind_label = KIND_LABELS.get(kind, kind)
            confirm = QMessageBox.question(
                self, "Дубль?",
                f"Уже есть «{dups[0].title}» ({kind_label}). Всё равно создать?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if confirm != QMessageBox.Yes:
                for i in range(self.list.count()):
                    if self.list.item(i).data(Qt.UserRole) == dups[0].id:
                        self.list.setCurrentRow(i)
                        break
                return
        e = repo.create_entity(self.session, kind=kind, title=title.strip())
        self._reload_list()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == e.id:
                self.list.setCurrentRow(i)
                break

    def _delete_entity(self) -> None:
        if self.current_id is None:
            return
        if not confirm_delete(self, "сущность и все её использования"):
            return
        repo.delete_entity(self.session, self.current_id)
        self.current_id = None
        self.title_edit.clear()
        self.body_edit.clear()
        self.notes_edit.clear()
        self.usages_list.clear()
        self.usage_label.setText("Использований: 0")
        self._reload_list()

    def _save(self) -> None:
        if self.current_id is None:
            return
        repo.update_entity(
            self.session, self.current_id,
            title=self.title_edit.text().strip(),
            kind=self.kind_edit.currentData(),
            status=self.status_edit.currentData(),
            body_md=self.body_edit.toPlainText(),
            notes=self.notes_edit.toPlainText() or None,
        )
        self._reload_list()
        QMessageBox.information(self, "Сохранено", "Сущность сохранена.")

    def _add_usage(self) -> None:
        if self.current_id is None:
            return
        labels = [lbl for _, lbl in USAGE_TARGETS]
        label, ok = QInputDialog.getItem(
            self, "Куда использовано", "Тип цели:", labels, 0, False
        )
        if not ok or not label:
            return
        target_type = next((val for val, lbl in USAGE_TARGETS if lbl == label), None)
        if target_type is None:
            return
        target_id_str, ok2 = QInputDialog.getText(self, "ID цели", "Числовой ID:")
        if not ok2 or not target_id_str.strip().isdigit():
            return
        target_id = int(target_id_str.strip())
        context, ok3 = QInputDialog.getText(self, "Контекст", "Как использовано (необязательно):")
        if not ok3:
            return
        repo.add_usage(
            self.session, self.current_id, target_type, target_id,
            context.strip() or None
        )
        self._reload_usages()
        self._reload_list()

    def _remove_usage(self) -> None:
        item = self.usages_list.currentItem()
        if item is None:
            return
        usage_id = item.data(Qt.UserRole)
        repo.remove_usage(self.session, usage_id)
        self._reload_usages()
        self._reload_list()