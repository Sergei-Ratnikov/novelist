from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QSplitter, QVBoxLayout, QHBoxLayout, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QLineEdit, QTextEdit,
    QComboBox, QMessageBox, QInputDialog, QTabWidget, QTextBrowser
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.repositories import lore as repo
from novelist.repositories import characters as chars_repo
from novelist.repositories import geography as geo_repo
from novelist.repositories import manuscript as ms_repo
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


LINK_KINDS = [
    ("character", "персонаж"),
    ("location", "локация"),
    ("scene", "сцена"),
]
LINK_KIND_LABELS = dict(LINK_KINDS)


class LoreView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.current_id: int | None = None

        self.category_filter = QComboBox()
        self.category_filter.addItem("Все категории", None)
        self.category_filter.currentIndexChanged.connect(self._reload_list)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по названию…")
        self.search.textChanged.connect(self._filter_list)

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_select)

        btn_add = QPushButton("+ Статья")
        btn_add.clicked.connect(self._add_article)
        btn_del = QPushButton("Удалить")
        btn_del.clicked.connect(self._delete_article)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.category_filter)
        left_layout.addWidget(self.search)
        left_layout.addWidget(self.list)
        row = QHBoxLayout()
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        left_layout.addLayout(row)

        self.title_edit = QLineEdit()
        self.category_edit = QComboBox()
        self.category_edit.setEditable(True)
        self.category_edit.addItems([
            "география", "история", "религия", "политика",
            "магия", "технологии", "обычаи", "языки", "другое"
        ])

        self.body_edit = QTextEdit()
        self.body_edit.setPlaceholderText("Текст статьи в Markdown…")
        self.preview = QTextBrowser()

        edit_widget = QWidget()
        edit_layout = QVBoxLayout(edit_widget)
        edit_layout.addWidget(QLabel("Название:"))
        edit_layout.addWidget(self.title_edit)
        edit_layout.addWidget(QLabel("Категория:"))
        edit_layout.addWidget(self.category_edit)
        edit_layout.addWidget(QLabel("Текст:"))
        edit_layout.addWidget(self.body_edit)

        preview_widget = QWidget()
        preview_layout = QVBoxLayout(preview_widget)
        preview_layout.addWidget(QLabel("Предпросмотр:"))
        preview_layout.addWidget(self.preview)

        self.tabs = QTabWidget()
        self.tabs.addTab(edit_widget, "Редактор")
        self.tabs.addTab(preview_widget, "Предпросмотр")

        btn_preview = QPushButton("Обновить предпросмотр")
        btn_preview.clicked.connect(self._update_preview)

        btn_save = QPushButton("Сохранить статью")
        btn_save.clicked.connect(self._save_article)

        self.links_list = QListWidget()
        btn_add_link = QPushButton("+ Ссылка")
        btn_add_link.clicked.connect(self._add_link)
        btn_del_link = QPushButton("Удалить ссылку")
        btn_del_link.clicked.connect(self._delete_link)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self.tabs)
        right_layout.addWidget(btn_preview)
        right_layout.addWidget(QLabel("Ссылки на сущности:"))
        right_layout.addWidget(self.links_list)
        row_l = QHBoxLayout()
        row_l.addWidget(btn_add_link)
        row_l.addWidget(btn_del_link)
        right_layout.addLayout(row_l)
        right_layout.addWidget(btn_save)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([350, 850])

        layout = QVBoxLayout(self)
        layout.addWidget(splitter)

        self._reload_categories()
        self._reload_list()

        install_delete_shortcut(self.list, self._delete_article)
        install_delete_shortcut(self.links_list, self._delete_link)

    def _reload_categories(self) -> None:
        current = self.category_filter.currentData()
        self.category_filter.blockSignals(True)
        self.category_filter.clear()
        self.category_filter.addItem("Все категории", None)
        for cat in repo.list_categories(self.session):
            self.category_filter.addItem(cat, cat)
        idx = self.category_filter.findData(current)
        if idx >= 0:
            self.category_filter.setCurrentIndex(idx)
        self.category_filter.blockSignals(False)

    def _reload_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        category = self.category_filter.currentData()
        for a in repo.list_articles(self.session, category=category):
            item = QListWidgetItem(f"{a.title} [{a.category or '—'}]")
            item.setData(Qt.UserRole, a.id)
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
        self._load_article()

    def _load_article(self) -> None:
        if self.current_id is None:
            return
        a = repo.get_article(self.session, self.current_id)
        if not a:
            return
        self.title_edit.setText(a.title or "")
        self.category_edit.setCurrentText(a.category or "другое")
        self.body_edit.setPlainText(a.body_md or "")
        self._update_preview()
        self._reload_links()

    def _update_preview(self) -> None:
        import html, re
        text = self.body_edit.toPlainText()
        text = html.escape(text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
        text = text.replace("\n", "<br>")
        self.preview.setHtml(text)

    def _add_article(self) -> None:
        title, ok = QInputDialog.getText(self, "Новая статья", "Название:")
        if not ok or not title.strip():
            return
        dups = repo.find_duplicates(self.session, title.strip())
        if dups:
            confirm = QMessageBox.question(
                self, "Дубль?",
                f"Статья «{dups[0].title}» уже есть. Создать ещё одну?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if confirm != QMessageBox.Yes:
                for i in range(self.list.count()):
                    if self.list.item(i).data(Qt.UserRole) == dups[0].id:
                        self.list.setCurrentRow(i)
                        break
                return
        a = repo.create_article(self.session, title=title.strip(), category="другое")
        self._reload_categories()
        self._reload_list()
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == a.id:
                self.list.setCurrentRow(i)
                break

    def _delete_article(self) -> None:
        if self.current_id is None:
            return
        if not confirm_delete(self, "статью"):
            return
        repo.delete_article(self.session, self.current_id)
        self.current_id = None
        self.title_edit.clear()
        self.body_edit.clear()
        self.preview.clear()
        self.links_list.clear()
        self._reload_categories()
        self._reload_list()

    def _save_article(self) -> None:
        if self.current_id is None:
            return
        repo.update_article(
            self.session, self.current_id,
            title=self.title_edit.text().strip(),
            category=self.category_edit.currentText().strip() or None,
            body_md=self.body_edit.toPlainText(),
        )
        self._reload_categories()
        self._reload_list()
        self._update_preview()
        QMessageBox.information(self, "Сохранено", "Статья сохранена.")

    def _reload_links(self) -> None:
        import re
        self.links_list.clear()
        if self.current_id is None:
            return
        a = repo.get_article(self.session, self.current_id)
        if not a:
            return
        pattern = re.compile(r"\[\[(\w+):([^\]]+)\]\]")
        for m in pattern.finditer(a.body_md or ""):
            kind, name = m.group(1), m.group(2)
            kind_label = LINK_KIND_LABELS.get(kind, kind)
            item = QListWidgetItem(f"{kind_label}: {name}")
            item.setData(Qt.UserRole, (kind, name))
            self.links_list.addItem(item)

    def _add_link(self) -> None:
        if self.current_id is None:
            return
        labels = [lbl for _, lbl in LINK_KINDS]
        label, ok = QInputDialog.getItem(
            self, "Тип ссылки", "Тип:", labels, 0, False
        )
        if not ok or not label:
            return
        kind = next((val for val, lbl in LINK_KINDS if lbl == label), None)
        if kind is None:
            return

        if kind == "character":
            characters = chars_repo.list_characters(self.session)
            if not characters:
                QMessageBox.information(self, "Нет персонажей", "Создай персонажа.")
                return
            names = [c.name for c in characters]
            name, ok2 = QInputDialog.getItem(self, "Ссылка", "Персонаж:", names, 0, False)
        elif kind == "location":
            locations = geo_repo.list_locations(self.session)
            if not locations:
                QMessageBox.information(self, "Нет локаций", "Создай локацию.")
                return
            names = [l.name for l in locations]
            name, ok2 = QInputDialog.getItem(self, "Ссылка", "Локация:", names, 0, False)
        else:
            volumes = ms_repo.load_tree(self.session)
            scenes = []
            for v in volumes:
                for p in v.parts:
                    for c in p.chapters:
                        for s in c.scenes:
                            scenes.append(s.title)
            if not scenes:
                QMessageBox.information(self, "Нет сцен", "В рукописи нет сцен.")
                return
            name, ok2 = QInputDialog.getItem(self, "Ссылка", "Сцена:", scenes, 0, False)
        if not ok2 or not name:
            return
        a = repo.get_article(self.session, self.current_id)
        if not a:
            return
        link = f"[[{kind}:{name}]]"
        a.body_md = (a.body_md or "") + f"\n{link}\n"
        self.session.commit()
        self.body_edit.setPlainText(a.body_md or "")
        self._update_preview()
        self._reload_links()

    def _delete_link(self) -> None:
        item = self.links_list.currentItem()
        if item is None or self.current_id is None:
            return
        kind, name = item.data(Qt.UserRole)
        a = repo.get_article(self.session, self.current_id)
        if not a:
            return
        link = f"[[{kind}:{name}]]"
        a.body_md = (a.body_md or "").replace(link, "")
        self.session.commit()
        self.body_edit.setPlainText(a.body_md or "")
        self._update_preview()
        self._reload_links()