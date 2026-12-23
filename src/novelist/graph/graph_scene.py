from __future__ import annotations
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsItem, QGraphicsEllipseItem,
    QGraphicsTextItem, QGraphicsLineItem
)


class NodeItem(QGraphicsEllipseItem):
    """Перетаскиваемый узел графа."""

    def __init__(
        self,
        node_type: str,
        node_id: int,
        label: str,
        radius: float = 30.0,
        fill_color: str = "#4a90d9",
        text_color: Qt.GlobalColor | str = Qt.white,
        border_color: str = "#555",
    ) -> None:
        super().__init__(-radius, -radius, radius * 2, radius * 2)
        self.node_type = node_type
        self.node_id = node_id
        self.radius = radius
        self.edges: list["EdgeItem"] = []
        self.setFlags(
            QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        # узлы рисуются ПОВЕРХ рёбер
        self.setZValue(10)
        self.setBrush(QBrush(QColor(fill_color)))
        self.setPen(QPen(QColor(border_color), 2))

        self.label_item = QGraphicsTextItem(label, self)
        self.label_item.setDefaultTextColor(QColor(text_color))
        self.label_item.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.label_item.setZValue(11)
        br = self.label_item.boundingRect()
        self.label_item.setPos(-br.width() / 2, -br.height() / 2)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for edge in self.edges:
                edge.update_position()
        return super().itemChange(change, value)

    def add_edge(self, edge: "EdgeItem") -> None:
        self.edges.append(edge)

    def center(self) -> QPointF:
        return self.scenePos()


class EdgeItem(QGraphicsLineItem):
    """Ребро между двумя узлами."""

    def __init__(self, source: NodeItem, target: NodeItem, label: str, color: str = "#888") -> None:
        super().__init__()
        self.source = source
        self.target = target
        self.setPen(QPen(QColor(color), 2))
        # рёбра рисуются ПОД узлами
        self.setZValue(1)
        source.add_edge(self)
        target.add_edge(self)

        self.label_item = QGraphicsTextItem(label)
        self.label_item.setDefaultTextColor(QColor(color))
        self.label_item.setFont(QFont("Segoe UI", 8))
        self.label_item.setZValue(2)
        if source.scene():
            source.scene().addItem(self.label_item)

        self.update_position()

    def update_position(self) -> None:
        if not self.source or not self.target:
            return
        p1 = self.source.center()
        p2 = self.target.center()
        self.setLine(p1.x(), p1.y(), p2.x(), p2.y())
        if hasattr(self, "label_item") and self.label_item:
            mid = QPointF((p1.x() + p2.x()) / 2, (p1.y() + p2.y()) / 2)
            br = self.label_item.boundingRect()
            self.label_item.setPos(mid.x() - br.width() / 2, mid.y() - br.height() / 2)


class GraphView(QGraphicsView):
    """QGraphicsView с зумом колёсиком и панорамированием."""

    def __init__(self, scene: QGraphicsScene) -> None:
        super().__init__(scene)
        self.setRenderHint(self.renderHints())
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor("#f5f5f5")))

    def wheelEvent(self, event) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)