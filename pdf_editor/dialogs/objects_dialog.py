"""Manage the editable objects on a page: text, shapes, drawings and images.

The dialog applies changes to the model **live** so the user sees a fresh
preview after every edit, supports **Undo** inside the dialog, and only keeps
the changes when *Done* is pressed \u2014 pressing *Cancel* (or closing) rolls
everything back.
"""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QRectF
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtWidgets import (
    QColorDialog, QDialog, QFileDialog, QGraphicsRectItem, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from pdf_editor.core import rendering


class ObjectsDialog(QDialog):
    def __init__(self, model, index: int, target_px: int = 780, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit objects on page")
        self.setModal(True)
        self.resize(940, 780)
        self.model = model
        self.index = index
        self._target_px = target_px
        self._applied = 0  # operations pushed onto the model's undo stack here
        self.committed = False

        root = QHBoxLayout(self)

        # --- Left: object list + controls ---------------------------------
        left = QVBoxLayout()
        left.addWidget(QLabel("<b>Objects on this page</b>"))
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._on_select)
        left.addWidget(self.list)

        left.addWidget(QLabel("Move selected object"))
        nud = QHBoxLayout()
        self.step = QSpinBox()
        self.step.setRange(1, 300)
        self.step.setValue(10)
        self.step.setSuffix(" px")
        nud.addWidget(QLabel("Step"))
        nud.addWidget(self.step)
        for text, dx, dy in [("\u25C0", -1, 0), ("\u25B6", 1, 0),
                             ("\u25B2", 0, -1), ("\u25BC", 0, 1)]:
            b = QPushButton(text)
            b.setFixedWidth(38)
            b.clicked.connect(lambda _=False, ax=dx, ay=dy: self._nudge(ax, ay))
            nud.addWidget(b)
        left.addLayout(nud)

        act = QHBoxLayout()
        self.color_btn = QPushButton("Color")
        self.color_btn.clicked.connect(self._recolor)
        self.replace_btn = QPushButton("Replace image\u2026")
        self.replace_btn.clicked.connect(self._replace_image)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("danger")
        self.delete_btn.clicked.connect(self._delete)
        act.addWidget(self.color_btn)
        act.addWidget(self.replace_btn)
        act.addWidget(self.delete_btn)
        left.addLayout(act)

        foot = QHBoxLayout()
        self.undo_btn = QPushButton("\u21B6 Undo")
        self.undo_btn.clicked.connect(self._undo)
        foot.addWidget(self.undo_btn)
        foot.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        done_btn = QPushButton("Done")
        done_btn.setObjectName("accent")
        done_btn.clicked.connect(self._commit)
        foot.addWidget(cancel_btn)
        foot.addWidget(done_btn)
        left.addLayout(foot)

        left_wrap = QWidget()
        left_wrap.setLayout(left)
        left_wrap.setFixedWidth(330)
        root.addWidget(left_wrap)

        # --- Right: live preview with highlight ---------------------------
        self.scene = QGraphicsScene(self)
        self.view = QGraphicsView(self.scene)
        self.view.viewport().installEventFilter(self)
        root.addWidget(self.view, 1)
        self._highlight: Optional[QGraphicsRectItem] = None
        self._scale = 1.0
        self._objects: List[dict] = []

        self._render()
        self._reload_objects()
        self._update_buttons()

    # ================================================================== #
    def eventFilter(self, obj, event):  # noqa: N802 (Qt override)
        """Let the user click an object directly in the preview to select it."""
        from PySide6.QtCore import QEvent
        if obj is self.view.viewport() and event.type() == QEvent.MouseButtonPress:
            scene_pt = self.view.mapToScene(event.position().toPoint())
            x, y = scene_pt.x() / self._scale, scene_pt.y() / self._scale
            # Pick the smallest object whose rect contains the click (topmost).
            best_row, best_area = None, None
            for row, o in enumerate(self._objects):
                x0, y0, x1, y1 = o["rect"]
                if x0 <= x <= x1 and y0 <= y <= y1:
                    area = (x1 - x0) * (y1 - y0)
                    if best_area is None or area < best_area:
                        best_area, best_row = area, row
            if best_row is not None:
                self.list.setCurrentRow(best_row)
                return True
        return super().eventFilter(obj, event)
    def _render(self) -> None:
        """Render the current page state into the preview scene."""
        page = self.model.page(self.index)
        self._scale = rendering.zoom_for_width(page, self._target_px)
        pixmap = rendering.render_pixmap(page, self._scale)
        self.scene.clear()
        self._highlight = None
        self.scene.addPixmap(pixmap)
        self.scene.setSceneRect(QRectF(pixmap.rect()))

    def _reload_objects(self) -> None:
        self._objects = self.model.list_page_objects(self.index)
        self.list.blockSignals(True)
        self.list.clear()
        for obj in self._objects:
            QListWidgetItem(obj["label"], self.list)
        self.list.blockSignals(False)
        if self._objects:
            self.list.setCurrentRow(0)
        else:
            self._on_select(-1)

    def _refresh(self) -> None:
        self._render()
        self._reload_objects()
        self._update_buttons()

    # ------------------------------------------------------------------ #
    def _current(self) -> Optional[dict]:
        row = self.list.currentRow()
        if 0 <= row < len(self._objects):
            return self._objects[row]
        return None

    def _on_select(self, row: int) -> None:
        self._update_buttons()
        if self._highlight is not None:
            self.scene.removeItem(self._highlight)
            self._highlight = None
        obj = self._current()
        if obj is None:
            return
        x0, y0, x1, y1 = obj["rect"]
        s = self._scale
        rect = QRectF(x0 * s, y0 * s, (x1 - x0) * s, (y1 - y0) * s)
        item = QGraphicsRectItem(rect)
        item.setPen(QPen(QColor(66, 133, 244), 2))
        item.setBrush(QBrush(QColor(66, 133, 244, 60)))
        self.scene.addItem(item)
        self._highlight = item

    def _update_buttons(self) -> None:
        obj = self._current()
        is_shape = obj is not None and obj["kind"] == "shape"
        is_image = obj is not None and obj["kind"] == "image"
        self.color_btn.setEnabled(is_shape)
        self.replace_btn.setEnabled(is_image)
        self.delete_btn.setEnabled(obj is not None)
        self.undo_btn.setEnabled(self._applied > 0)

    # ------------------------------------------------------------------ #
    def _apply(self, fn, keep_row: Optional[int] = None) -> None:
        """Run a model mutation, count it, and refresh the preview."""
        try:
            fn()
        except Exception:
            return
        self._applied += 1
        self._refresh()
        if keep_row is not None and 0 <= keep_row < self.list.count():
            self.list.setCurrentRow(keep_row)

    def _nudge(self, dx_sign: int, dy_sign: int) -> None:
        obj = self._current()
        if obj is None or obj["kind"] == "image":
            return
        row = self.list.currentRow()
        step = self.step.value() / self._scale
        self._apply(lambda: self.model.move_object(
            self.index, obj, dx_sign * step, dy_sign * step), keep_row=row)

    def _recolor(self) -> None:
        obj = self._current()
        if obj is None or obj["kind"] != "shape":
            return
        color = QColorDialog.getColor(QColor(0, 0, 0), self, "Shape color")
        if not color.isValid():
            return
        row = self.list.currentRow()
        rgb = (color.redF(), color.greenF(), color.blueF())
        self._apply(lambda: self.model.restyle_shape(
            self.index, obj["xref"], color=rgb), keep_row=row)

    def _replace_image(self) -> None:
        obj = self._current()
        if obj is None or obj["kind"] != "image":
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose replacement image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp);;All files (*.*)")
        if not path:
            return
        row = self.list.currentRow()
        self._apply(lambda: self.model.replace_image_object(
            self.index, obj["xref"], path), keep_row=row)

    def _delete(self) -> None:
        obj = self._current()
        if obj is None:
            return
        self._apply(lambda: self.model.delete_object(self.index, obj))

    # ------------------------------------------------------------------ #
    def _undo(self) -> None:
        if self._applied <= 0:
            return
        if self.model.undo():
            self._applied -= 1
            self._refresh()

    def _commit(self) -> None:
        self.committed = self._applied > 0
        self.accept()

    def reject(self) -> None:  # noqa: D401 (Qt override) - rollback on cancel
        while self._applied > 0 and self.model.undo():
            self._applied -= 1
        self.committed = False
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if self._applied > 0 and not self.committed:
            while self._applied > 0 and self.model.undo():
                self._applied -= 1
        super().closeEvent(event)
