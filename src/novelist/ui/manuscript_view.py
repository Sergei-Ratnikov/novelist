from __future__ import annotations
from datetime import date
from PySide6.QtCore import Qt, QDate, QSettings
from PySide6.QtGui import QColor, QTextCursor, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QWidget, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QHBoxLayout, QPushButton, QTextEdit, QLabel, QInputDialog,
    QMessageBox, QMenu, QFileDialog, QListWidget, QListWidgetItem,
    QLineEdit, QTabWidget, QAbstractItemView
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.db.models import Volume, Part, Chapter, Scene, Line
from novelist.repositories import manuscript as repo
from novelist.repositories import lines as lines_repo
from novelist.repositories import characters as chars_repo
from novelist.services.importer import import_docx
from novelist.services.exporter import export_docx_by_volume
from novelist.ui.date_widget import OptionalDateEdit
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


ROLE_LINE_ID = Qt.UserRole
ROLE_LINE_TEXT = Qt.UserRole + 1

DEFAULT_FONT_SIZE = 12
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 40


def _count_text(text: str | None) -> tuple[int, int]:
    """Возвращает (слов, символов)."""
    if not text:
        return 0, 0
    words = len(text.split())
    chars = len(text)
    return words, chars


class ManuscriptTree(QTreeWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setDragDropMode(QTreeWidget.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSelectionMode(QTreeWidget.SingleSelection)
        self.drop_callback = None

    def dropEvent(self, event) -> None:
        pos = self.dropIndicatorPosition()
        if pos == QAbstractItemView.OnItem:
            target = self.itemAt(event.position().toPoint())
            source = self.currentItem()
            if target is not None and source is not None:
                tdata = target.data(0, Qt.UserRole)
                sdata = source.data(0, Qt.UserRole)
                if tdata and sdata:
                    allowed = (
                        (sdata[0] == "scene" and tdata[0] == "chapter") or
                        (sdata[0] == "chapter" and tdata[0] == "part") or
                        (sdata[0] == "part" and tdata[0] == "volume")
                    )
                    if not allowed:
                        event.ignore()
                        return
        super().dropEvent(event)
        if self.drop_callback:
            self.drop_callback()


class ManuscriptView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.current_scene_id: int | None = None
        self.settings = QSettings("novelist", "novelist")
        self.font_size = DEFAULT_FONT_SIZE

        self.tree = ManuscriptTree()
        self.tree.setHeaderLabel("Рукопись")
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        self.tree.itemSelectionChanged.connect(self._on_select)
        self.tree.drop_callback = self._on_tree_drop

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.tree)

        self.scene_title = QLabel("Сцена не выбрана")
        self.scene_title.setStyleSheet("font-weight: bold; font-size: 14px;")

        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText(
            "Теги через ; — например: троп:избранный;настроение:мрачное"
        )

        self.date_widget = OptionalDateEdit(with_checkbox=True)

        btn_font_minus = QPushButton("A−")
        btn_font_minus.setFixedWidth(40)
        btn_font_minus.clicked.connect(self._decrease_font)

        btn_font_plus = QPushButton("A+")
        btn_font_plus.setFixedWidth(40)
        btn_font_plus.clicked.connect(self._increase_font)

        self.font_label = QLabel(f"{self.font_size} pt")
        self.font_label.setFixedWidth(40)
        self.font_label.setAlignment(Qt.AlignCenter)

        font_row = QWidget()
        font_layout = QHBoxLayout(font_row)
        font_layout.setContentsMargins(0, 0, 0, 0)
        font_layout.addStretch()
        font_layout.addWidget(QLabel("Шрифт:"))
        font_layout.addWidget(btn_font_minus)
        font_layout.addWidget(self.font_label)
        font_layout.addWidget(btn_font_plus)

        self.editor = QTextEdit()
        self.editor.setPlaceholderText("Финальный текст сцены…")

        self.draft_editor = QTextEdit()
        self.draft_editor.setPlaceholderText("Черновик сцены…")

        self.text_tabs = QTabWidget()
        self.text_tabs.addTab(self.editor, "Текст")
        self.text_tabs.addTab(self.draft_editor, "Черновик")
        self.text_tabs.currentChanged.connect(self._highlight_lines)

        btn_mark_line = QPushButton("Это реплика")
        btn_mark_line.clicked.connect(self._mark_line)

        self.lines_list = QListWidget()
        self.lines_list.setMaximumHeight(150)
        self.lines_list.itemDoubleClicked.connect(self._on_line_double_clicked)

        btn_delete_line = QPushButton("Удалить реплику")
        btn_delete_line.clicked.connect(self._delete_selected_line)

        btn_save = QPushButton("Сохранить сцену")
        btn_save.clicked.connect(self._save_scene)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self.scene_title)
        right_layout.addWidget(self.tags_edit)
        right_layout.addWidget(self.date_widget)
        right_layout.addWidget(font_row)
        right_layout.addWidget(self.text_tabs)
        right_layout.addWidget(btn_mark_line)
        right_layout.addWidget(self.lines_list)
        right_layout.addWidget(btn_delete_line)
        right_layout.addWidget(btn_save)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([420, 780])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self._apply_font_size()
        self._reload_tree()
        self._restore_last_scene()

        install_delete_shortcut(self.tree, self._delete_selected_tree_node)
        install_delete_shortcut(self.lines_list, self._delete_selected_line)

        self._rename_shortcut = QShortcut(QKeySequence(Qt.Key_F2), self.tree)
        self._rename_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._rename_shortcut.activated.connect(self._rename_selected_node)

    # ---------- Размер шрифта ----------
    def _apply_font_size(self) -> None:
        for ed in (self.editor, self.draft_editor):
            f = ed.font()
            f.setPointSize(self.font_size)
            ed.setFont(f)
        self.font_label.setText(f"{self.font_size} pt")

    def _increase_font(self) -> None:
        if self.font_size < MAX_FONT_SIZE:
            self.font_size += 1
            self._apply_font_size()

    def _decrease_font(self) -> None:
        if self.font_size > MIN_FONT_SIZE:
            self.font_size -= 1
            self._apply_font_size()

    # ---------- Восстановление последней сцены ----------
    def _restore_last_scene(self) -> None:
        scene_id = self.settings.value("last_scene_id")
        if scene_id is None:
            return
        try:
            scene_id = int(scene_id)
        except (ValueError, TypeError):
            return
        scene = repo.get_scene(self.session, scene_id)
        if not scene:
            return
        self._open_scene(scene_id)
        item = self._find_tree_item("scene", scene_id)
        if item is not None:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(item)
            self.tree.scrollToItem(item)
            self.tree.blockSignals(False)

    # ---------- Дерево с объёмами ----------
    @staticmethod
    def _fmt_volume(words: int, chars: int) -> str:
        if words == 0 and chars == 0:
            return ""
        return f" ({words} сл., {chars} зн.)"

    def _reload_tree(self) -> None:
        self.tree.blockSignals(True)
        self.tree.clear()
        volumes = repo.load_tree(self.session)

        for v in volumes:
            v_words = v_chars = 0
            v_item = QTreeWidgetItem([f"Том: {v.title}"])
            v_item.setData(0, Qt.UserRole, ("volume", v.id))
            self.tree.addTopLevelItem(v_item)

            for p in v.parts:
                p_words = p_chars = 0
                p_item = QTreeWidgetItem([f"Часть: {p.title}"])
                p_item.setData(0, Qt.UserRole, ("part", p.id))
                v_item.addChild(p_item)

                for c in p.chapters:
                    c_words = c_chars = 0
                    c_item = QTreeWidgetItem([f"Глава: {c.title}"])
                    c_item.setData(0, Qt.UserRole, ("chapter", c.id))
                    p_item.addChild(c_item)

                    for s in c.scenes:
                        sw, sc = _count_text(s.text)
                        s_item = QTreeWidgetItem([
                            f"Сцена: {s.title}{self._fmt_volume(sw, sc)}"
                        ])
                        s_item.setData(0, Qt.UserRole, ("scene", s.id))
                        c_item.addChild(s_item)
                        c_words += sw
                        c_chars += sc

                    c_item.setText(0, f"Глава: {c.title}{self._fmt_volume(c_words, c_chars)}")
                    p_words += c_words
                    p_chars += c_chars

                p_item.setText(0, f"Часть: {p.title}{self._fmt_volume(p_words, p_chars)}")
                v_words += p_words
                v_chars += p_chars

            v_item.setText(0, f"Том: {v.title}{self._fmt_volume(v_words, v_chars)}")

        self.tree.expandAll()
        self.tree.blockSignals(False)

    def _on_tree_drop(self) -> None:
        for i in range(self.tree.topLevelItemCount()):
            v_item = self.tree.topLevelItem(i)
            vdata = v_item.data(0, Qt.UserRole)
            if not vdata or vdata[0] != "volume":
                continue
            v = self.session.get(Volume, vdata[1])
            if v:
                v.order = i
            for j in range(v_item.childCount()):
                p_item = v_item.child(j)
                pdata = p_item.data(0, Qt.UserRole)
                if not pdata or pdata[0] != "part":
                    continue
                p = self.session.get(Part, pdata[1])
                if p:
                    p.volume_id = vdata[1]
                    p.order = j
                for k in range(p_item.childCount()):
                    c_item = p_item.child(k)
                    cdata = c_item.data(0, Qt.UserRole)
                    if not cdata or cdata[0] != "chapter":
                        continue
                    c = self.session.get(Chapter, cdata[1])
                    if c:
                        c.part_id = pdata[1]
                        c.order = k
                    for m in range(c_item.childCount()):
                        s_item = c_item.child(m)
                        sdata = s_item.data(0, Qt.UserRole)
                        if not sdata or sdata[0] != "scene":
                            continue
                        s = self.session.get(Scene, sdata[1])
                        if s:
                            s.chapter_id = cdata[1]
                            s.order = m
        self.session.commit()
        self._reload_tree()

    def _selected_node(self) -> tuple[str, int] | None:
        items = self.tree.selectedItems()
        if not items:
            return None
        return items[0].data(0, Qt.UserRole)

    def _find_tree_item(self, kind: str, node_id: int) -> QTreeWidgetItem | None:
        def walk(item: QTreeWidgetItem):
            data = item.data(0, Qt.UserRole)
            if data and data[0] == kind and data[1] == node_id:
                return item
            for i in range(item.childCount()):
                found = walk(item.child(i))
                if found:
                    return found
            return None

        for i in range(self.tree.topLevelItemCount()):
            found = walk(self.tree.topLevelItem(i))
            if found:
                return found
        return None

    # ---------- Контекстное меню ----------
    def _show_context_menu(self, pos) -> None:
        item = self.tree.itemAt(pos)
        menu = QMenu(self)
        node = item.data(0, Qt.UserRole) if item else None

        if node is None:
            menu.addAction("+ Том", self._add_volume)
        else:
            kind, node_id = node
            if kind == "volume":
                menu.addAction("+ Часть", lambda: self._add_part(node_id))
            elif kind == "part":
                menu.addAction("+ Глава", lambda: self._add_chapter(node_id))
            elif kind == "chapter":
                menu.addAction("+ Сцена", lambda: self._add_scene(node_id))
            elif kind == "scene":
                menu.addAction("Открыть", lambda: self._open_scene(node_id))
            menu.addSeparator()
            menu.addAction("Переименовать (F2)", self._rename_selected_node)
            menu.addAction("Удалить", lambda: self._delete_node(kind, node_id))

        menu.exec(self.tree.viewport().mapToGlobal(pos))

    # ---------- Переименование ----------
    def _rename_selected_node(self) -> None:
        node = self._selected_node()
        if node is None:
            return
        kind, node_id = node
        self._rename_node(kind, node_id)

    def _rename_node(self, kind: str, node_id: int) -> None:
        labels = {"volume": "том", "part": "часть", "chapter": "главу", "scene": "сцену"}
        model_map = {"volume": Volume, "part": Part, "chapter": Chapter, "scene": Scene}
        model = model_map.get(kind)
        if model is None:
            return
        obj = self.session.get(model, node_id)
        if not obj:
            return
        new_title, ok = QInputDialog.getText(
            self, "Переименовать",
            f"Новое название для {labels.get(kind, 'элемента')}:",
            text=obj.title or "",
        )
        if not ok:
            return
        new_title = new_title.strip()
        if not new_title:
            return
        obj.title = new_title
        self.session.commit()
        self._reload_tree()

        if kind == "scene" and self.current_scene_id == node_id:
            self.scene_title.setText(f"Сцена: {new_title}")

    # ---------- Действия ----------
    def _add_volume(self) -> None:
        title, ok = QInputDialog.getText(self, "Новый том", "Название:")
        if ok and title.strip():
            repo.create_volume(self.session, title.strip())
            self._reload_tree()

    def _add_part(self, volume_id: int) -> None:
        title, ok = QInputDialog.getText(self, "Новая часть", "Название:")
        if ok and title.strip():
            repo.create_part(self.session, volume_id, title.strip())
            self._reload_tree()

    def _add_chapter(self, part_id: int) -> None:
        title, ok = QInputDialog.getText(self, "Новая глава", "Название:")
        if ok and title.strip():
            repo.create_chapter(self.session, part_id, title.strip())
            self._reload_tree()

    def _add_scene(self, chapter_id: int) -> None:
        title, ok = QInputDialog.getText(self, "Новая сцена", "Название:")
        if ok and title.strip():
            repo.create_scene(self.session, chapter_id, title.strip())
            self._reload_tree()

    def _delete_selected_tree_node(self) -> None:
        node = self._selected_node()
        if node is None:
            return
        kind, node_id = node
        self._delete_node(kind, node_id)

    def _delete_node(self, kind: str, node_id: int) -> None:
        labels = {
            "volume": "том и всё вложенное",
            "part": "часть и всё вложенное",
            "chapter": "главу и всё вложенное",
            "scene": "сцену",
        }
        if not confirm_delete(self, labels.get(kind, "элемент")):
            return
        if kind == "volume":
            repo.delete_volume(self.session, node_id)
        elif kind == "part":
            repo.delete_part(self.session, node_id)
        elif kind == "chapter":
            repo.delete_chapter(self.session, node_id)
        elif kind == "scene":
            repo.delete_scene(self.session, node_id)
        self.current_scene_id = None
        self.editor.clear()
        self.draft_editor.clear()
        self.tags_edit.clear()
        self.lines_list.clear()
        self.date_widget.clear()
        self.scene_title.setText("Сцена не выбрана")
        self.settings.remove("last_scene_id")
        self._reload_tree()

    # ---------- Импорт / экспорт ----------
    def import_from_word(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите .docx", "", "Word документ (*.docx)"
        )
        if not path:
            return
        try:
            stats = import_docx(self.session, path)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка импорта", str(e))
            return
        self._reload_tree()
        QMessageBox.information(
            self, "Импорт завершён",
            f"Томов: {stats['volumes']}\nЧастей: {stats['parts']}\n"
            f"Глав: {stats['chapters']}\nСцен: {stats['scenes']}\n"
            f"Абзацев: {stats['paragraphs']}"
        )

    def export_to_word(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Выберите папку для экспорта томов"
        )
        if not folder:
            return
        try:
            stats = export_docx_by_volume(self.session, folder)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))
            return
        files_block = "\n".join(stats.get("files_list", []))
        QMessageBox.information(
            self, "Экспорт завершён",
            f"Томов: {stats['volumes']}\n"
            f"Файлов: {stats['files']}\n"
            f"Частей: {stats['parts']}\n"
            f"Глав: {stats['chapters']}\n"
            f"Сцен: {stats['scenes']}\n"
            f"Абзацев: {stats['paragraphs']}\n\n"
            f"Файлы:\n{files_block}"
        )

    # ---------- Выбор в дереве ----------
    def _on_select(self) -> None:
        node = self._selected_node()
        if node and node[0] == "scene":
            self._open_scene(node[1])

    def _open_scene(self, scene_id: int) -> None:
        scene = repo.get_scene(self.session, scene_id)
        if not scene:
            return
        self.current_scene_id = scene_id
        self.settings.setValue("last_scene_id", scene_id)
        self.scene_title.setText(f"Сцена: {scene.title}")
        self.editor.blockSignals(True)
        self.editor.setPlainText(scene.text or "")
        self.editor.blockSignals(False)
        self.draft_editor.blockSignals(True)
        self.draft_editor.setPlainText(scene.draft_text or "")
        self.draft_editor.blockSignals(False)
        self.tags_edit.setText(scene.tags or "")
        self.date_widget.set_date(scene.world_date)
        self._reload_lines()

    def open_scene_and_highlight(self, scene_id: int, needle: str) -> None:
        self.text_tabs.setCurrentIndex(0)
        self._open_scene(scene_id)

        item = self._find_tree_item("scene", scene_id)
        if item is not None:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(item)
            self.tree.scrollToItem(item)
            self.tree.blockSignals(False)

        if not needle:
            return

        editor = self.editor
        text = editor.toPlainText()
        idx = text.find(needle)
        if idx == -1:
            return
        cursor = editor.textCursor()
        cursor.setPosition(idx)
        editor.setTextCursor(cursor)
        editor.ensureCursorVisible()
        editor.setFocus()

    def _on_text_changed(self) -> None:
        pass

    def _save_scene(self) -> None:
        if self.current_scene_id is None:
            return
        scene = self.session.get(Scene, self.current_scene_id)
        if not scene:
            return
        scene.text = self.editor.toPlainText()
        scene.draft_text = self.draft_editor.toPlainText() or None
        scene.tags = self.tags_edit.text().strip() or None
        scene.world_date = self.date_widget.get_date()
        self.session.commit()
        self._reload_tree()
        QMessageBox.information(self, "Сохранено", "Сцена сохранена.")

    # ---------- Реплики ----------
    def _active_editor(self) -> QTextEdit:
        return self.text_tabs.currentWidget()

    def _mark_line(self) -> None:
        if self.current_scene_id is None:
            QMessageBox.information(self, "Нет сцены", "Сначала открой сцену.")
            return
        cursor = self._active_editor().textCursor()
        selected = cursor.selectedText().strip()
        if not selected:
            QMessageBox.information(
                self, "Нет выделения",
                "Выдели фрагмент текста — это будет реплика."
            )
            return

        characters = chars_repo.list_characters(self.session)
        if not characters:
            QMessageBox.information(
                self, "Нет персонажей",
                "Сначала создай персонажа на вкладке «Персонажи»."
            )
            return

        names = [c.name for c in characters]
        name, ok = QInputDialog.getItem(
            self, "Кто говорит?", "Персонаж:", names, 0, False
        )
        if not ok or not name:
            return
        speaker = next(c for c in characters if c.name == name)

        lines_repo.create_line(
            self.session, self.current_scene_id, speaker.id, selected
        )
        self._reload_lines()

    def _reload_lines(self) -> None:
        self.lines_list.clear()
        if self.current_scene_id is None:
            return
        for line in lines_repo.list_lines_for_scene(self.session, self.current_scene_id):
            speaker = chars_repo.get_character(self.session, line.speaker_id)
            speaker_name = speaker.name if speaker else "?"
            item = QListWidgetItem(f"[{speaker_name}] {line.text}")
            item.setData(ROLE_LINE_ID, line.id)
            item.setData(ROLE_LINE_TEXT, line.text)
            if speaker and speaker.color:
                item.setBackground(QColor(speaker.color))
            self.lines_list.addItem(item)
        self._highlight_lines()

    def _on_line_double_clicked(self, item: QListWidgetItem) -> None:
        needle = item.data(ROLE_LINE_TEXT)
        if not needle:
            return
        editor = self._active_editor()
        text = editor.toPlainText()
        idx = text.find(needle)
        if idx == -1:
            editor = self.editor
            text = editor.toPlainText()
            idx = text.find(needle)
            if idx == -1:
                return
            self.text_tabs.setCurrentIndex(0)
        cursor = editor.textCursor()
        cursor.setPosition(idx)
        editor.setTextCursor(cursor)
        editor.ensureCursorVisible()
        editor.setFocus()

    def _highlight_lines(self) -> None:
        editor = self._active_editor()
        if self.current_scene_id is None:
            editor.setExtraSelections([])
            return
        text = editor.toPlainText()
        if not text:
            editor.setExtraSelections([])
            return

        selections = []
        for line in lines_repo.list_lines_for_scene(self.session, self.current_scene_id):
            speaker = chars_repo.get_character(self.session, line.speaker_id)
            if not speaker or not speaker.color:
                continue
            needle = line.text
            if not needle:
                continue
            start = 0
            while True:
                idx = text.find(needle, start)
                if idx == -1:
                    break
                sel = QTextEdit.ExtraSelection()
                cursor = editor.textCursor()
                cursor.setPosition(idx)
                cursor.setPosition(idx + len(needle), QTextCursor.KeepAnchor)
                sel.cursor = cursor
                color = QColor(speaker.color)
                sel.format.setBackground(color)
                selections.append(sel)
                start = idx + len(needle)

        editor.setExtraSelections(selections)

    def _delete_selected_line(self) -> None:
        item = self.lines_list.currentItem()
        if item is None:
            return
        line_id = item.data(ROLE_LINE_ID)
        if line_id is None:
            return
        if not confirm_delete(self, "реплику"):
            return
        lines_repo.delete_line(self.session, line_id)
        self._reload_lines()