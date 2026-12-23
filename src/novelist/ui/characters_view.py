from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget, QSplitter, QListWidget, QListWidgetItem, QVBoxLayout,
    QHBoxLayout, QPushButton, QLineEdit, QTextEdit, QLabel,
    QFormLayout, QInputDialog, QMessageBox, QTabWidget, QColorDialog
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.repositories import characters as repo
from novelist.repositories import lines as lines_repo
from novelist.ui.character_states_view import CharacterStatesView
from novelist.ui.date_widget import OptionalDateEdit
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


class CharactersView(QWidget):
    line_double_clicked = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.current_id: int | None = None

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_select)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по имени…")
        self.search.textChanged.connect(self._filter_list)

        btn_add = QPushButton("+ Персонаж")
        btn_add.clicked.connect(self._add_character)
        btn_del = QPushButton("Удалить")
        btn_del.clicked.connect(self._delete_character)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.search)
        left_layout.addWidget(self.list)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        left_layout.addLayout(row)

        # Досье
        self.name_edit = QLineEdit()
        self.birth_date = OptionalDateEdit(with_checkbox=True)
        self.appearance_edit = QTextEdit()
        self.personality_edit = QTextEdit()
        self.goals_edit = QTextEdit()
        self.fears_edit = QTextEdit()
        self.arc_edit = QTextEdit()
        self.notes_edit = QTextEdit()

        self.color_value = "#ffffff"
        self.color_button = QPushButton("Выбрать цвет…")
        self.color_button.clicked.connect(self._choose_color)
        self.color_preview = QLabel("    ")
        self.color_preview.setFixedSize(60, 20)
        color_row = QWidget()
        color_layout = QHBoxLayout(color_row)
        color_layout.setContentsMargins(0, 0, 0, 0)
        color_layout.addWidget(self.color_preview)
        color_layout.addWidget(self.color_button)
        color_layout.addStretch()

        form = QFormLayout()
        form.addRow("Имя:", self.name_edit)
        form.addRow("Цвет:", color_row)
        form.addRow("Дата рождения:", self.birth_date)
        form.addRow("Внешность:", self.appearance_edit)
        form.addRow("Характер:", self.personality_edit)
        form.addRow("Цели:", self.goals_edit)
        form.addRow("Страхи:", self.fears_edit)
        form.addRow("Арка:", self.arc_edit)
        form.addRow("Заметки:", self.notes_edit)

        self.card_widget = QWidget()
        self.card_widget.setLayout(form)

        # Речь
        self.sp_register = QLineEdit()
        self.sp_favorite = QLineEdit()
        self.sp_forbidden = QLineEdit()
        self.sp_address = QLineEdit()
        self.sp_notes = QTextEdit()

        sp_form = QFormLayout()
        sp_form.addRow("Регистр/стиль:", self.sp_register)
        sp_form.addRow("Любимые слова:", self.sp_favorite)
        sp_form.addRow("Запрещённые слова:", self.sp_forbidden)
        sp_form.addRow("Обращения:", self.sp_address)
        sp_form.addRow("Заметки:", self.sp_notes)

        self.sp_widget = QWidget()
        self.sp_widget.setLayout(sp_form)

        # Реплики
        self.lines_list = QListWidget()
        self.lines_list.itemChanged.connect(self._on_line_checked)
        self.lines_list.itemDoubleClicked.connect(self._on_line_double_clicked)

        self.lines_widget = QWidget()
        lines_layout = QVBoxLayout(self.lines_widget)
        lines_layout.addWidget(QLabel("Все реплики персонажа (двойной клик — открыть сцену):"))
        lines_layout.addWidget(self.lines_list)

        # Состояния
        self.states_view = CharacterStatesView(character_id=0)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.card_widget, "Досье")
        self.tabs.addTab(self.sp_widget, "Речь")
        self.tabs.addTab(self.lines_widget, "Реплики")
        self.tabs.addTab(self.states_view, "Состояния")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        btn_save = QPushButton("Сохранить")
        btn_save.clicked.connect(self._save)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self.tabs)
        right_layout.addWidget(btn_save)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([300, 900])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self._reload_list()

        install_delete_shortcut(self.list, self._delete_character)

    # ---------- Цвет ----------
    def _choose_color(self) -> None:
        initial = QColor(self.color_value or "#ffffff")
        color = QColorDialog.getColor(initial, self, "Цвет персонажа")
        if color.isValid():
            self.color_value = color.name()
            self.color_preview.setStyleSheet(
                f"background: {self.color_value}; border: 1px solid #888;"
            )

    # ---------- Вкладки ----------
    def _on_tab_changed(self, index: int) -> None:
        widget = self.tabs.widget(index)
        if widget is self.lines_widget and self.current_id is not None:
            self._reload_lines()
        elif widget is self.states_view and self.current_id is not None:
            self._replace_states_view()

    # ---------- Список ----------
    def _reload_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for c in repo.list_characters(self.session):
            item = QListWidgetItem(c.name)
            item.setData(Qt.UserRole, c.id)
            if c.color:
                item.setBackground(QColor(c.color))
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
        self._load_character()
        self._replace_states_view()

    def _replace_states_view(self) -> None:
        if self.current_id is None:
            return
        idx = self.tabs.indexOf(self.states_view)
        if idx < 0:
            return
        new_view = CharacterStatesView(character_id=self.current_id)
        self.tabs.removeTab(idx)
        self.tabs.insertTab(idx, new_view, "Состояния")
        self.states_view = new_view
        if self.tabs.currentIndex() == idx:
            self.tabs.setCurrentIndex(idx)

    def _load_character(self) -> None:
        if self.current_id is None:
            return
        c = repo.get_character(self.session, self.current_id)
        if not c:
            return
        self.name_edit.setText(c.name or "")
        self.birth_date.set_date(repo.parse_date(c.age))
        self.appearance_edit.setPlainText(c.appearance or "")
        self.personality_edit.setPlainText(c.personality or "")
        self.goals_edit.setPlainText(c.goals or "")
        self.fears_edit.setPlainText(c.fears or "")
        self.arc_edit.setPlainText(c.arc or "")
        self.notes_edit.setPlainText(c.notes or "")

        self.color_value = c.color or "#ffffff"
        self.color_preview.setStyleSheet(
            f"background: {self.color_value}; border: 1px solid #888;"
        )

        sp = c.speech_profile
        self.sp_register.setText((sp.register if sp else "") or "")
        self.sp_favorite.setText((sp.favorite_words if sp else "") or "")
        self.sp_forbidden.setText((sp.forbidden_words if sp else "") or "")
        self.sp_address.setText((sp.address_forms if sp else "") or "")
        self.sp_notes.setPlainText((sp.notes if sp else "") or "")

        self._reload_lines()

    def _reload_lines(self) -> None:
        self.lines_list.blockSignals(True)
        self.lines_list.clear()
        if self.current_id is None:
            self.lines_list.blockSignals(False)
            return
        self.session.expire_all()
        for line in lines_repo.list_lines_for_character(self.session, self.current_id):
            item = QListWidgetItem(line.text)
            item.setData(Qt.UserRole, line.id)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if line.style_checked else Qt.Unchecked)
            self.lines_list.addItem(item)
        self.lines_list.blockSignals(False)

    def _on_line_checked(self, item: QListWidgetItem) -> None:
        line_id = item.data(Qt.UserRole)
        checked = item.checkState() == Qt.Checked
        lines_repo.set_style_checked(self.session, line_id, checked)

    def _on_line_double_clicked(self, item: QListWidgetItem) -> None:
        line_id = item.data(Qt.UserRole)
        if line_id is not None:
            self.line_double_clicked.emit(line_id)

    # ---------- Действия ----------
    def _add_character(self) -> None:
        name, ok = QInputDialog.getText(self, "Новый персонаж", "Имя:")
        if ok and name.strip():
            c = repo.create_character(self.session, name.strip())
            self._reload_list()
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.UserRole) == c.id:
                    self.list.setCurrentRow(i)
                    break

    def _delete_character(self) -> None:
        if self.current_id is None:
            return
        if not confirm_delete(self, "персонажа"):
            return
        repo.delete_character(self.session, self.current_id)
        self.current_id = None
        self._reload_list()

    def _save(self) -> None:
        if self.current_id is None:
            return
        birth = self.birth_date.get_date()
        repo.update_character(
            self.session, self.current_id,
            name=self.name_edit.text().strip(),
            color=self.color_value or None,
            age=repo.format_date(birth) if birth else None,
            appearance=self.appearance_edit.toPlainText(),
            personality=self.personality_edit.toPlainText(),
            goals=self.goals_edit.toPlainText(),
            fears=self.fears_edit.toPlainText(),
            arc=self.arc_edit.toPlainText(),
            notes=self.notes_edit.toPlainText(),
        )
        sp = repo.get_or_create_speech_profile(self.session, self.current_id)
        repo.update_speech_profile(
            self.session, sp.id,
            register=self.sp_register.text().strip() or None,
            favorite_words=self.sp_favorite.text().strip() or None,
            forbidden_words=self.sp_forbidden.text().strip() or None,
            address_forms=self.sp_address.text().strip() or None,
            notes=self.sp_notes.toPlainText(),
        )
        self._reload_list()
        QMessageBox.information(self, "Сохранено", "Персонаж сохранён.")