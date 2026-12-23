from __future__ import annotations
from PySide6.QtCore import Qt, QDate
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QGraphicsScene,
    QCheckBox, QDateEdit, QLabel, QMessageBox, QInputDialog,
    QSplitter, QListWidget, QListWidgetItem
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.db.models import Relation
from novelist.repositories import characters as chars_repo
from novelist.repositories import relations as repo
from novelist.graph.graph_scene import GraphView, NodeItem, EdgeItem
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


RELATION_COLORS = {
    "родство": "#c0392b",
    "дружба": "#27ae60",
    "вражда": "#e74c3c",
    "любовь": "#e91e63",
    "долг": "#8e44ad",
}


class RelationsGraphView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.scene = QGraphicsScene()
        self.scene.setSceneRect(-2000, -2000, 4000, 4000)
        self.view = GraphView(self.scene)

        self.date_check = QCheckBox("Фильтр по дате")
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setEnabled(False)
        self.date_check.toggled.connect(self.date_edit.setEnabled)

        btn_rebuild = QPushButton("Перестроить")
        btn_rebuild.clicked.connect(self._rebuild)

        btn_add_relation = QPushButton("+ Связь")
        btn_add_relation.clicked.connect(self._add_relation)

        btn_edit_relation = QPushButton("Редактировать связь")
        btn_edit_relation.clicked.connect(self._edit_relation)

        btn_del_relation = QPushButton("Удалить связь")
        btn_del_relation.clicked.connect(self._delete_relation)

        self.relations_list = QListWidget()
        self.relations_list.itemDoubleClicked.connect(self._edit_relation_item)

        top = QHBoxLayout()
        top.addWidget(self.date_check)
        top.addWidget(self.date_edit)
        top.addWidget(btn_rebuild)
        top.addStretch()

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("Связи:"))
        left_layout.addWidget(self.relations_list)
        row = QHBoxLayout()
        row.addWidget(btn_add_relation)
        row.addWidget(btn_edit_relation)
        row.addWidget(btn_del_relation)
        left_layout.addLayout(row)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(self.view)
        splitter.setSizes([300, 900])

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(splitter)

        self._rebuild()

        install_delete_shortcut(self.relations_list, self._delete_relation)

    def _rebuild(self) -> None:
        self.scene.clear()
        self.relations_list.clear()

        characters = chars_repo.list_characters(self.session)
        if not characters:
            return

        world_date = self.date_edit.date().toPython() if self.date_check.isChecked() else None
        relations = repo.list_relations_at_date(self.session, world_date)
        layout_positions = repo.get_layout(self.session, "relations")

        nodes: dict[int, NodeItem] = {}
        import math
        n = len(characters)
        for i, c in enumerate(characters):
            pos = layout_positions.get(("character", c.id))
            if pos is None:
                angle = 2 * math.pi * i / max(n, 1)
                pos = (400 * math.cos(angle), 400 * math.sin(angle))
            node = NodeItem(
                "character", c.id, c.name,
                fill_color=c.color or "#ffffff",
                text_color=Qt.black,
                border_color="#555",
            )
            node.setPos(pos[0], pos[1])
            self.scene.addItem(node)
            nodes[c.id] = node

        for r in relations:
            a = nodes.get(r.char_a_id)
            b = nodes.get(r.char_b_id)
            if not a or not b:
                continue
            color = RELATION_COLORS.get(r.type, "#888")
            edge = EdgeItem(a, b, r.type, color)
            self.scene.addItem(edge)

            item = QListWidgetItem(
                f"{a.label_item.toPlainText()} — {b.label_item.toPlainText()} [{r.type}]"
            )
            item.setData(Qt.UserRole, r.id)
            self.relations_list.addItem(item)

        self.view.fitInView(self.scene.itemsBoundingRect(), Qt.KeepAspectRatio)
        self.view.scale(0.8, 0.8)

    def _save_layout(self) -> None:
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                pos = item.pos()
                repo.save_layout(
                    self.session, "relations",
                    item.node_type, item.node_id, pos.x(), pos.y()
                )

    def closeEvent(self, event) -> None:
        self._save_layout()
        super().closeEvent(event)

    def hideEvent(self, event) -> None:
        self._save_layout()
        super().hideEvent(event)

    def _add_relation(self) -> None:
        characters = chars_repo.list_characters(self.session)
        if len(characters) < 2:
            QMessageBox.information(self, "Мало персонажей", "Нужно минимум два персонажа.")
            return
        names = [c.name for c in characters]
        name_a, ok = QInputDialog.getItem(self, "Связь", "Первый персонаж:", names, 0, False)
        if not ok:
            return
        name_b, ok = QInputDialog.getItem(self, "Связь", "Второй персонаж:", names, 0, False)
        if not ok:
            return
        c_a = next(c for c in characters if c.name == name_a)
        c_b = next(c for c in characters if c.name == name_b)
        if c_a.id == c_b.id:
            QMessageBox.information(self, "Ошибка", "Персонажи должны быть разными.")
            return
        rtype, ok = QInputDialog.getItem(
            self, "Связь", "Тип:",
            list(RELATION_COLORS.keys()) + ["другое"], 0, True
        )
        if not ok or not rtype.strip():
            return
        repo.create_relation(self.session, c_a.id, c_b.id, rtype.strip())
        self._rebuild()

    def _edit_relation_item(self, item: QListWidgetItem) -> None:
        self.relations_list.setCurrentItem(item)
        self._edit_relation()

    def _edit_relation(self) -> None:
        item = self.relations_list.currentItem()
        if item is None:
            return
        relation_id = item.data(Qt.UserRole)
        r = self.session.get(Relation, relation_id)
        if not r:
            return
        rtype, ok = QInputDialog.getItem(
            self, "Тип связи", "Тип:",
            list(RELATION_COLORS.keys()) + ["другое"], 0, True
        )
        if ok and rtype.strip():
            repo.update_relation(self.session, relation_id, type=rtype.strip())
            self._rebuild()

    def _delete_relation(self) -> None:
        item = self.relations_list.currentItem()
        if item is None:
            return
        relation_id = item.data(Qt.UserRole)
        if not confirm_delete(self, "связь"):
            return
        repo.delete_relation(self.session, relation_id)
        self._rebuild()