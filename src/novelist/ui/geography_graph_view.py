from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QGraphicsScene,
    QLabel, QMessageBox, QInputDialog, QSplitter, QListWidget,
    QListWidgetItem, QDoubleSpinBox, QFormLayout, QLineEdit,
    QTextEdit, QCheckBox, QComboBox
)
from sqlalchemy.orm import Session

from novelist.db.engine import SessionLocal
from novelist.db.models import Location, Route
from novelist.repositories import geography as repo
from novelist.repositories import relations as layout_repo
from novelist.graph.graph_scene import GraphView, NodeItem, EdgeItem
from novelist.ui.delete_helper import confirm_delete, install_delete_shortcut


LOCATION_TYPES = ["мир", "страна", "регион", "город", "деревня", "дом", "комната", "другое"]


class GeographyGraphView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.session: Session = SessionLocal()
        self.scene = QGraphicsScene()
        self.scene.setSceneRect(-2000, -2000, 4000, 4000)
        self.view = GraphView(self.scene)
        self.current_location_id: int | None = None
        self.current_route_id: int | None = None
        self._loading = False

        btn_rebuild = QPushButton("Перестроить")
        btn_rebuild.clicked.connect(self._rebuild)

        self.locations_list = QListWidget()
        self.locations_list.currentItemChanged.connect(self._on_location_select)
        btn_add_loc = QPushButton("+ Локация")
        btn_add_loc.clicked.connect(self._add_location)
        btn_del_loc = QPushButton("Удалить локацию")
        btn_del_loc.clicked.connect(self._delete_location)

        self.routes_list = QListWidget()
        self.routes_list.currentItemChanged.connect(self._on_route_select)
        btn_add_route = QPushButton("+ Маршрут")
        btn_add_route.clicked.connect(self._add_route)
        btn_del_route = QPushButton("Удалить маршрут")
        btn_del_route.clicked.connect(self._delete_route)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("Локации:"))
        left_layout.addWidget(self.locations_list)
        row_l = QHBoxLayout()
        row_l.addWidget(btn_add_loc)
        row_l.addWidget(btn_del_loc)
        left_layout.addLayout(row_l)
        left_layout.addWidget(QLabel("Маршруты:"))
        left_layout.addWidget(self.routes_list)
        row_r = QHBoxLayout()
        row_r.addWidget(btn_add_route)
        row_r.addWidget(btn_del_route)
        left_layout.addLayout(row_r)

        self.loc_name = QLineEdit()
        self.loc_type = QComboBox()
        for t in LOCATION_TYPES:
            self.loc_type.addItem(t, t)
        self.loc_desc = QTextEdit()
        self.loc_desc.setPlaceholderText("Описание локации…")
        btn_save_loc = QPushButton("Сохранить локацию")
        btn_save_loc.clicked.connect(self._save_location)

        loc_form = QWidget()
        loc_layout = QFormLayout(loc_form)
        loc_layout.addRow("Название:", self.loc_name)
        loc_layout.addRow("Тип:", self.loc_type)
        loc_layout.addRow("Описание:", self.loc_desc)
        loc_layout.addRow(btn_save_loc)

        self.route_from = QComboBox()
        self.route_to = QComboBox()
        self.route_dist = QDoubleSpinBox()
        self.route_dist.setMaximum(1_000_000)
        self.route_dist.setSuffix(" км")
        self.route_bidir = QCheckBox("Двунаправленный")
        self.route_bidir.setChecked(True)
        btn_save_route = QPushButton("Сохранить маршрут")
        btn_save_route.clicked.connect(self._save_route)

        route_form = QWidget()
        route_layout = QFormLayout(route_form)
        route_layout.addRow("Откуда:", self.route_from)
        route_layout.addRow("Куда:", self.route_to)
        route_layout.addRow("Расстояние:", self.route_dist)
        route_layout.addRow("", self.route_bidir)
        route_layout.addRow(btn_save_route)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("Карточка локации:"))
        right_layout.addWidget(loc_form)
        right_layout.addWidget(QLabel("Карточка маршрута:"))
        right_layout.addWidget(route_form)
        right_layout.addStretch()

        splitter_left = QSplitter(Qt.Vertical)
        splitter_left.addWidget(left)
        splitter_left.addWidget(right)
        splitter_left.setSizes([400, 400])

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(splitter_left)
        splitter.addWidget(self.view)
        splitter.setSizes([400, 800])

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(btn_rebuild)
        top.addStretch()
        layout.addLayout(top)
        layout.addWidget(splitter)

        self._rebuild()

        install_delete_shortcut(self.locations_list, self._delete_location)
        install_delete_shortcut(self.routes_list, self._delete_route)

    def _rebuild(self) -> None:
        self._loading = True
        try:
            self.scene.clear()
            self.locations_list.blockSignals(True)
            self.locations_list.clear()
            self.locations_list.blockSignals(False)
            self.routes_list.blockSignals(True)
            self.routes_list.clear()
            self.routes_list.blockSignals(False)

            locations = repo.list_locations(self.session)
            routes = repo.list_routes(self.session)
            layout_positions = layout_repo.get_layout(self.session, "geography")

            nodes: dict[int, NodeItem] = {}
            import math
            n = len(locations)
            for i, loc in enumerate(locations):
                pos = layout_positions.get(("location", loc.id))
                if pos is None:
                    angle = 2 * math.pi * i / max(n, 1)
                    pos = (400 * math.cos(angle), 400 * math.sin(angle))
                node = NodeItem("location", loc.id, loc.name)
                node.setPos(pos[0], pos[1])
                self.scene.addItem(node)
                nodes[loc.id] = node

                item = QListWidgetItem(f"{loc.name} ({loc.type or '—'})")
                item.setData(Qt.UserRole, loc.id)
                self.locations_list.addItem(item)

            for r in routes:
                a = nodes.get(r.from_location_id)
                b = nodes.get(r.to_location_id)
                if not a or not b:
                    continue
                label = f"{r.distance_km:g} км" if r.distance_km else "маршрут"
                edge = EdgeItem(a, b, label, "#3498db")
                self.scene.addItem(edge)

                item = QListWidgetItem(
                    f"{a.label_item.toPlainText()} → {b.label_item.toPlainText()} ({label})"
                )
                item.setData(Qt.UserRole, r.id)
                self.routes_list.addItem(item)

            self._reload_route_combos(locations)
            self.view.fitInView(self.scene.itemsBoundingRect(), Qt.KeepAspectRatio)
            self.view.scale(0.8, 0.8)
        finally:
            self._loading = False

    def _reload_route_combos(self, locations: list[Location]) -> None:
        self.route_from.blockSignals(True)
        self.route_to.blockSignals(True)
        self.route_from.clear()
        self.route_to.clear()
        for loc in locations:
            self.route_from.addItem(loc.name, loc.id)
            self.route_to.addItem(loc.name, loc.id)
        self.route_from.blockSignals(False)
        self.route_to.blockSignals(False)

    def _save_layout(self) -> None:
        for item in self.scene.items():
            if isinstance(item, NodeItem):
                pos = item.pos()
                layout_repo.save_layout(
                    self.session, "geography",
                    item.node_type, item.node_id, pos.x(), pos.y()
                )

    def closeEvent(self, event) -> None:
        self._save_layout()
        super().closeEvent(event)

    def hideEvent(self, event) -> None:
        self._save_layout()
        super().hideEvent(event)

    def _on_location_select(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None or self._loading:
            return
        self.current_location_id = current.data(Qt.UserRole)
        loc = repo.get_location(self.session, self.current_location_id)
        if not loc:
            return
        self.loc_name.setText(loc.name or "")
        idx = self.loc_type.findData(loc.type)
        if idx >= 0:
            self.loc_type.setCurrentIndex(idx)
        self.loc_desc.setPlainText(loc.description or "")

    def _add_location(self) -> None:
        name, ok = QInputDialog.getText(self, "Новая локация", "Название:")
        if not ok or not name.strip():
            return
        repo.create_location(self.session, name=name.strip(), type="другое")
        self._rebuild()

    def _delete_location(self) -> None:
        if self.current_location_id is None:
            return
        if not confirm_delete(self, "локацию и её маршруты"):
            return
        repo.delete_location(self.session, self.current_location_id)
        self.current_location_id = None
        self._rebuild()

    def _save_location(self) -> None:
        if self.current_location_id is None:
            return
        repo.update_location(
            self.session, self.current_location_id,
            name=self.loc_name.text().strip(),
            type=self.loc_type.currentData(),
            description=self.loc_desc.toPlainText() or None,
        )
        self._rebuild()
        QMessageBox.information(self, "Сохранено", "Локация сохранена.")

    def _on_route_select(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None or self._loading:
            return
        self.current_route_id = current.data(Qt.UserRole)
        r = repo.get_route(self.session, self.current_route_id)
        if not r:
            return
        idx = self.route_from.findData(r.from_location_id)
        if idx >= 0:
            self.route_from.setCurrentIndex(idx)
        idx = self.route_to.findData(r.to_location_id)
        if idx >= 0:
            self.route_to.setCurrentIndex(idx)
        self.route_dist.setValue(r.distance_km or 0)
        self.route_bidir.setChecked(bool(r.bidirectional))

    def _add_route(self) -> None:
        if self.route_from.count() < 2:
            QMessageBox.information(self, "Мало локаций", "Нужно минимум две локации.")
            return
        from_id = self.route_from.currentData()
        to_id = self.route_to.currentData()
        if from_id is None or to_id is None or from_id == to_id:
            QMessageBox.information(self, "Ошибка", "Локации должны быть разными.")
            return
        repo.create_route(self.session, from_id, to_id)
        self._rebuild()

    def _delete_route(self) -> None:
        if self.current_route_id is None:
            return
        if not confirm_delete(self, "маршрут"):
            return
        repo.delete_route(self.session, self.current_route_id)
        self.current_route_id = None
        self._rebuild()

    def _save_route(self) -> None:
        if self.current_route_id is None:
            return
        repo.update_route(
            self.session, self.current_route_id,
            from_location_id=self.route_from.currentData(),
            to_location_id=self.route_to.currentData(),
            distance_km=self.route_dist.value() or None,
            bidirectional=self.route_bidir.isChecked(),
        )
        self._rebuild()
        QMessageBox.information(self, "Сохранено", "Маршрут сохранён.")