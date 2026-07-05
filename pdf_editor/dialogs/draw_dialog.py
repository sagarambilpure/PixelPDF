"""Freehand drawing dialog with multiple pen colors, widths, a highlighter and
an eraser. Strokes are captured in page coordinates and drawn onto the PDF."""
from __future__ import annotations

from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QDialog, QDialogButtonBox, QGraphicsScene,
    QGraphicsView, QHBoxLayout, QLabel, QPushButton, QSlider, QToolButton,
    QVBoxLayout,
)


class _Stroke:
    __slots__ = ("points", "color", "width", "opacity")

    def __init__(self, color: QColor, width: float, opacity: float):
        self.points: List[QPointF] = []
        self.color = color
        self.width = width
        self.opacity = opacity


class _Canvas(QGraphicsView):
    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self._scene.addPixmap(pixmap)
        self._scene.setSceneRect(QRectF(pixmap.rect()))
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setMouseTracking(True)

        self.pen_color = QColor(220, 30, 30)
        self.pen_width = 3.0
        self.opacity = 1.0
        self.eraser = False
        self.strokes: List[_Stroke] = []
        self._active: Optional[_Stroke] = None
        self._items: list = []

    # -- drawing ------------------------------------------------------- #
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pt = self.mapToScene(event.position().toPoint())
            if self.eraser:
                self._erase_at(pt)
            else:
                self._active = _Stroke(self.pen_color, self.pen_width, self.opacity)
                self._active.points.append(pt)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._active is not None and (event.buttons() & Qt.LeftButton):
            pt = self.mapToScene(event.position().toPoint())
            self._active.points.append(pt)
            self._redraw()
        elif self.eraser and (event.buttons() & Qt.LeftButton):
            self._erase_at(self.mapToScene(event.position().toPoint()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._active is not None:
            if len(self._active.points) >= 2:
                self.strokes.append(self._active)
            self._active = None
            self._redraw()
        super().mouseReleaseEvent(event)

    def _erase_at(self, pt: QPointF) -> None:
        radius = max(8.0, self.pen_width * 3)
        kept = []
        for s in self.strokes:
            if any((p - pt).manhattanLength() < radius for p in s.points):
                continue
            kept.append(s)
        if len(kept) != len(self.strokes):
            self.strokes = kept
            self._redraw()

    def undo_last(self) -> None:
        if self.strokes:
            self.strokes.pop()
            self._redraw()

    def clear_all(self) -> None:
        self.strokes.clear()
        self._redraw()

    def _redraw(self) -> None:
        for it in self._items:
            self._scene.removeItem(it)
        self._items.clear()
        to_draw = list(self.strokes)
        if self._active is not None:
            to_draw.append(self._active)
        for s in to_draw:
            pen = QPen(QColor(s.color.red(), s.color.green(), s.color.blue(),
                              int(s.opacity * 255)))
            pen.setWidthF(s.width)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            for a, b in zip(s.points, s.points[1:]):
                self._items.append(self._scene.addLine(a.x(), a.y(), b.x(), b.y(), pen))


class DrawDialog(QDialog):
    def __init__(self, page_pixmap: QPixmap, scale: float, parent=None,
                 existing_strokes=None):
        super().__init__(parent)
        self.setWindowTitle("Draw on page")
        self.setModal(True)
        self.resize(860, 900)
        self._scale = scale
        self.result_strokes: List[Tuple[list, tuple, float, float]] = []
        self._existing = existing_strokes or []

        root = QVBoxLayout(self)
        bar = QHBoxLayout()

        # Pen / eraser toggle.
        self.pen_btn = QToolButton()
        self.pen_btn.setText("\u270F Pen")
        self.pen_btn.setCheckable(True)
        self.pen_btn.setChecked(True)
        self.hi_btn = QToolButton()
        self.hi_btn.setText("\U0001F58D Highlighter")
        self.hi_btn.setCheckable(True)
        self.eraser_btn = QToolButton()
        self.eraser_btn.setText("\u232B Eraser")
        self.eraser_btn.setCheckable(True)
        mode_group = QButtonGroup(self)
        for b in (self.pen_btn, self.hi_btn, self.eraser_btn):
            mode_group.addButton(b)
            bar.addWidget(b)
        self.pen_btn.toggled.connect(self._update_mode)
        self.hi_btn.toggled.connect(self._update_mode)
        self.eraser_btn.toggled.connect(self._update_mode)

        bar.addSpacing(12)
        bar.addWidget(QLabel("Color"))
        self._swatches = QHBoxLayout()
        for col in ["#dc1e1e", "#1e63dc", "#1ea83c", "#111111", "#f5a623", "#ffffff"]:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setStyleSheet(f"background:{col}; border:1px solid #555; border-radius:4px;")
            b.clicked.connect(lambda _=False, c=col: self._set_color(QColor(c)))
            self._swatches.addWidget(b)
        bar.addLayout(self._swatches)
        more = QPushButton("More\u2026")
        more.clicked.connect(self._pick_color)
        bar.addWidget(more)

        bar.addSpacing(12)
        bar.addWidget(QLabel("Width"))
        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(1, 30)
        self.width_slider.setValue(3)
        self.width_slider.setFixedWidth(120)
        self.width_slider.valueChanged.connect(self._update_width)
        bar.addWidget(self.width_slider)
        bar.addStretch(1)

        undo = QPushButton("Undo stroke")
        undo.clicked.connect(lambda: self.canvas.undo_last())
        clear = QPushButton("Clear")
        clear.clicked.connect(lambda: self.canvas.clear_all())
        bar.addWidget(undo)
        bar.addWidget(clear)
        root.addLayout(bar)

        self.canvas = _Canvas(page_pixmap, self)
        root.addWidget(self.canvas, 1)
        self._load_existing()

        hint = QLabel("Draw with the mouse \u2022 use the eraser to remove any "
                      "stroke, including ones drawn earlier")
        hint.setStyleSheet("color:#9aa0a6; font-size:11px;")
        root.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    # ------------------------------------------------------------------ #
    def _update_mode(self) -> None:
        self.canvas.eraser = self.eraser_btn.isChecked()
        if self.hi_btn.isChecked():
            self.canvas.opacity = 0.35
            if self.width_slider.value() < 10:
                self.width_slider.setValue(14)
        elif self.pen_btn.isChecked():
            self.canvas.opacity = 1.0

    def _set_color(self, color: QColor) -> None:
        self.canvas.pen_color = color
        if self.eraser_btn.isChecked():
            self.pen_btn.setChecked(True)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(self.canvas.pen_color, self, "Pen color")
        if color.isValid():
            self._set_color(color)

    def _update_width(self, value: int) -> None:
        self.canvas.pen_width = float(value)
    def _load_existing(self) -> None:
        """Populate the canvas with strokes already on the page so they can be
        moved past / erased just like new ones. ``_existing`` points are in page
        coordinates; scale them to the rendered canvas space."""
        from PySide6.QtCore import QPointF
        sc = self._scale
        for pts, color, width, opacity in self._existing:
            stroke = _Stroke(QColor(int(color[0] * 255), int(color[1] * 255),
                                    int(color[2] * 255)), float(width) * sc,
                             float(opacity))
            stroke.points = [QPointF(x * sc, y * sc) for x, y in pts]
            if len(stroke.points) >= 2:
                self.canvas.strokes.append(stroke)
        self.canvas._redraw()

    def _on_accept(self) -> None:
        s = 1.0 / self._scale
        for stroke in self.canvas.strokes:
            pts = [(p.x() * s, p.y() * s) for p in stroke.points]
            if len(pts) < 2:
                continue
            color = (stroke.color.redF(), stroke.color.greenF(), stroke.color.blueF())
            self.result_strokes.append((pts, color, stroke.width * s, stroke.opacity))
        self.accept()
