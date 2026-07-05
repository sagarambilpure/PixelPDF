"""Interactive crop dialog: drag a rectangle over the page to crop to it."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QGraphicsItem, QGraphicsRectItem,
    QGraphicsScene, QGraphicsView, QLabel, QVBoxLayout,
)

_HANDLE = 14.0


class _CropRectItem(QGraphicsRectItem):
    def __init__(self, rect: QRectF, bounds: QRectF):
        super().__init__(rect)
        self._bounds = bounds
        self._resizing = False
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
        self.setPen(QPen(QColor(66, 133, 244), 2, Qt.SolidLine))
        self.setBrush(QBrush(QColor(66, 133, 244, 40)))

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        r = self.rect()
        painter.setBrush(QColor(66, 133, 244))
        painter.setPen(Qt.NoPen)
        painter.drawRect(QRectF(r.right() - _HANDLE, r.bottom() - _HANDLE, _HANDLE, _HANDLE))

    def _on_handle(self, pos: QPointF) -> bool:
        r = self.rect()
        return pos.x() >= r.right() - _HANDLE and pos.y() >= r.bottom() - _HANDLE

    def mousePressEvent(self, event):
        if self._on_handle(event.pos()):
            self._resizing = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resizing:
            r = self.rect()
            new_w = max(20.0, event.pos().x() - r.left())
            new_h = max(20.0, event.pos().y() - r.top())
            self.setRect(QRectF(r.left(), r.top(), new_w, new_h))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resizing = False
        super().mouseReleaseEvent(event)

    def scene_rect(self) -> QRectF:
        return self.mapRectToScene(self.rect())


class CropDialog(QDialog):
    def __init__(self, page_pixmap, scale: float, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Crop page")
        self.setModal(True)
        self.resize(820, 900)
        self._scale = scale
        self.result_rect: Optional[QRectF] = None
        self.apply_all = False

        layout = QVBoxLayout(self)
        self.scene = QGraphicsScene(self)
        self.scene.addPixmap(page_pixmap)
        bounds = QRectF(page_pixmap.rect())
        self.scene.setSceneRect(bounds)
        self.view = QGraphicsView(self.scene)
        layout.addWidget(self.view, 1)

        margin_w = page_pixmap.width() * 0.1
        margin_h = page_pixmap.height() * 0.1
        self.crop_item = _CropRectItem(
            QRectF(margin_w, margin_h, page_pixmap.width() - 2 * margin_w,
                   page_pixmap.height() - 2 * margin_h), bounds)
        self.scene.addItem(self.crop_item)

        self.all_pages = QCheckBox("Apply the same crop to all pages")
        layout.addWidget(self.all_pages)
        hint = QLabel("Drag the box to move \u2022 drag the blue corner to resize")
        hint.setStyleSheet("color:#9aa0a6; font-size:11px;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        r = self.crop_item.scene_rect()
        self.result_rect = QRectF(
            r.x() / self._scale, r.y() / self._scale,
            r.width() / self._scale, r.height() / self._scale)
        self.apply_all = self.all_pages.isChecked()
        self.accept()
