from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QTextBrowser
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.services.search import search_all, SearchHit


KIND_LABELS = {
    "character": "Персонаж",
    "scene": "Сцена",
    "lore": "Вики",
    "draft": "Черновик",
    "location": "Локация",
    "line": "Реплика",
}


class SearchView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()

        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Поиск по всему: персонажи, сцены, вики, черновик, локации, реплики…")
        self.query_edit.returnPressed.connect(self._run)

        btn_run = QPushButton("Найти")
        btn_run.clicked.connect(self._run)

        self.summary = QLabel("Введи запрос и нажми «Найти».")

        self.results = QListWidget()
        self.results.currentItemChanged.connect(self._on_select)

        self.detail = QTextBrowser()
        self.detail.setOpenExternalLinks(False)

        top = QHBoxLayout()
        top.addWidget(self.query_edit, 1)
        top.addWidget(btn_run)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.summary)
        layout.addWidget(self.results)
        layout.addWidget(QLabel("Детали:"))
        layout.addWidget(self.detail)

        self._hits: list[SearchHit] = []

    def _run(self) -> None:
        query = self.query_edit.text().strip()
        if not query:
            return
        self._hits = search_all(self.session, query)
        self.results.clear()
        self.detail.clear()
        self.summary.setText(f"Найдено: {len(self._hits)}")

        for hit in self._hits:
            label = f"[{KIND_LABELS.get(hit.kind, hit.kind)}] {hit.title}"
            if hit.extra:
                label += f" — {hit.extra}"
            if hit.snippet:
                label += f"\n    {hit.snippet[:120]}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, hit)
            self.results.addItem(item)

    def _on_select(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None:
            return
        hit: SearchHit = current.data(Qt.UserRole)
        html = f"<b>{hit.title}</b><br>"
        if hit.extra:
            html += f"<i>{hit.extra}</i><br><br>"
        if hit.snippet:
            html += hit.snippet.replace("\n", "<br>")
        self.detail.setHtml(html)