"""Interactive placement editor: drop a signature/photo (or typed text) onto a
page and drag/resize it, then apply. Uses QGraphicsView so positioning is exact
and visual.

The dialog exposes ``result_rect`` / ``result_point`` in *rendered page space*
(the same coordinate space the page image is drawn in), which the model converts
to PDF coordinates.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QGraphicsItem,
    QGraphicsPixmapItem, QGraphicsRectItem, QGraphicsScene, QGraphicsTextItem,
    QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider,
    QSpinBox, QVBoxLayout, QWidget,
)

_HANDLE = 12.0


class _ResizablePixmapItem(QGraphicsRectItem):
    """A rectangle containing a pixmap, movable and resizable via a corner handle."""

    def __init__(self, pixmap: QPixmap, init_rect: QRectF):
        super().__init__(init_rect)
        self._pixmap = pixmap
        self._resizing = False
        self.setFlags(
            QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPen(QPen(QColor(66, 133, 244), 1.5, Qt.DashLine))
        self.setBrush(QBrush(Qt.NoBrush))
        self.setAcceptHoverEvents(True)

    def paint(self, painter, option, widget=None):
        r = self.rect()
        painter.drawPixmap(r.toRect(), self._pixmap)
        super().paint(painter, option, widget)
        # Draw the resize handle (bottom-right).
        painter.setBrush(QColor(66, 133, 244))
        painter.setPen(Qt.NoPen)
        painter.drawRect(QRectF(r.right() - _HANDLE, r.bottom() - _HANDLE, _HANDLE, _HANDLE))

    def _on_handle(self, pos: QPointF) -> bool:
        r = self.rect()
        return (pos.x() >= r.right() - _HANDLE and pos.y() >= r.bottom() - _HANDLE)

    def mousePressEvent(self, event):
        if self._on_handle(event.pos()):
            self._resizing = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resizing:
            r = self.rect()
            aspect = self._pixmap.width() / max(1, self._pixmap.height())
            new_w = max(20.0, event.pos().x() - r.left())
            new_h = new_w / aspect
            self.setRect(QRectF(r.left(), r.top(), new_w, new_h))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resizing = False
        super().mouseReleaseEvent(event)

    def scene_rect(self) -> QRectF:
        return self.mapRectToScene(self.rect())


class _ShapeItem(QGraphicsRectItem):
    """A resizable rectangle that previews a rect / ellipse / line shape."""

    def __init__(self, init_rect: QRectF):
        super().__init__(init_rect)
        self.shape_type = "rect"
        self.stroke = QColor(220, 40, 40)
        self.fill: Optional[QColor] = None
        self.width = 2.0
        self._resizing = False
        self.setFlags(
            QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemSendsGeometryChanges)
        self.setPen(QPen(Qt.NoPen))

    def paint(self, painter, option, widget=None):
        r = self.rect()
        pen = QPen(self.stroke, self.width)
        painter.setPen(pen)
        painter.setBrush(QBrush(self.fill) if self.fill else QBrush(Qt.NoBrush))
        if self.shape_type == "ellipse":
            painter.drawEllipse(r)
        elif self.shape_type == "line":
            painter.drawLine(r.topLeft(), r.bottomRight())
        else:
            painter.drawRect(r)
        # Selection outline + handle.
        painter.setPen(QPen(QColor(66, 133, 244), 1, Qt.DashLine))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(r)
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
            new_w = max(10.0, event.pos().x() - r.left())
            new_h = max(10.0, event.pos().y() - r.top())
            self.setRect(QRectF(r.left(), r.top(), new_w, new_h))
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._resizing = False
        super().mouseReleaseEvent(event)

    def scene_rect(self) -> QRectF:
        return self.mapRectToScene(self.rect())


class PlacementDialog(QDialog):
    def __init__(self, page_pixmap: QPixmap, scale: float, mode: str = "image",
                 image_path: Optional[str] = None, parent=None,
                 initial: Optional[dict] = None):
        """``scale`` = rendered_pixels / pdf_point (so we can convert back)."""
        super().__init__(parent)
        titles = {"image": "Place image on page", "text": "Add / edit text",
                  "shape": "Add shape"}
        self.setWindowTitle(titles.get(mode, "Place"))
        self.setModal(True)
        self.resize(820, 900)
        self._scale = scale
        self._mode = mode
        self._text_color = QColor(0, 0, 0)
        self.result_rect: Optional[QRectF] = None
        self.result_point: Optional[QPointF] = None
        self.result_text: str = ""
        self.result_font: str = "Helvetica"
        self.result_fontsize: int = 18
        self.result_color = (0, 0, 0)
        self.result_keep_proportion: bool = True
        self.result_opacity: float = 1.0
        self._stroke_color = QColor(220, 40, 40)
        self._fill_color: Optional[QColor] = None

        layout = QVBoxLayout(self)

        self.scene = QGraphicsScene(self)
        self.scene.addPixmap(page_pixmap)
        self.scene.setSceneRect(QRectF(page_pixmap.rect()))
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHints(self.view.renderHints())
        layout.addWidget(self.view, 1)

        controls = QHBoxLayout()
        if mode == "image":
            pm = QPixmap(image_path)
            init_w = min(page_pixmap.width() * 0.35, pm.width())
            init_h = init_w * (pm.height() / max(1, pm.width()))
            self.item = _ResizablePixmapItem(
                pm, QRectF(page_pixmap.width() * 0.5, page_pixmap.height() * 0.7,
                           init_w, init_h))
            self.scene.addItem(self.item)

            self.keep_prop = QCheckBox("Keep aspect ratio")
            self.keep_prop.setChecked(True)
            controls.addWidget(self.keep_prop)
            controls.addWidget(QLabel("Opacity"))
            self.opacity = QSlider(Qt.Horizontal)
            self.opacity.setRange(20, 100)
            self.opacity.setValue(100)
            self.opacity.setFixedWidth(140)
            controls.addWidget(self.opacity)
        elif mode == "shape":
            init = QRectF(page_pixmap.width() * 0.3, page_pixmap.height() * 0.3,
                          page_pixmap.width() * 0.35, page_pixmap.height() * 0.2)
            self.shape_item = _ShapeItem(init)
            self.scene.addItem(self.shape_item)

            controls.addWidget(QLabel("Shape"))
            self.shape_combo = QComboBox()
            self.shape_combo.addItem("Rectangle", "rect")
            self.shape_combo.addItem("Ellipse", "ellipse")
            self.shape_combo.addItem("Line", "line")
            self.shape_combo.currentIndexChanged.connect(self._update_shape)
            controls.addWidget(self.shape_combo)
            controls.addWidget(QLabel("Border"))
            self.border_width = QSpinBox()
            self.border_width.setRange(1, 30)
            self.border_width.setValue(2)
            self.border_width.valueChanged.connect(self._update_shape)
            controls.addWidget(self.border_width)
            stroke_btn = QPushButton("Line color")
            stroke_btn.clicked.connect(self._pick_stroke)
            controls.addWidget(stroke_btn)
            self.fill_check = QCheckBox("Fill")
            self.fill_check.toggled.connect(self._toggle_fill)
            controls.addWidget(self.fill_check)
            self.fill_btn = QPushButton("Fill color")
            self.fill_btn.setEnabled(False)
            self.fill_btn.clicked.connect(self._pick_fill)
            controls.addWidget(self.fill_btn)
            controls.addStretch(1)
        else:  # text
            fonts = ["Helvetica", "Helvetica Bold", "Times", "Times Bold",
                     "Courier", "Courier Bold"]
            init = initial or {}
            init_text = init.get("text", "Your text")
            init_size = int(init.get("fontsize", 20))
            if "color" in init:
                c = init["color"]
                self._text_color = QColor(int(c[0] * 255), int(c[1] * 255),
                                          int(c[2] * 255))
            self.text_item = QGraphicsTextItem(init_text)
            self.text_item.setFlags(
                QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable)
            self.text_item.setDefaultTextColor(self._text_color)
            self.text_item.setFont(QFont("Helvetica", init_size))
            pos = init.get("pos")
            if pos is not None:
                self.text_item.setPos(pos[0], pos[1])
            else:
                self.text_item.setPos(page_pixmap.width() * 0.4,
                                      page_pixmap.height() * 0.4)
            self.scene.addItem(self.text_item)

            controls.addWidget(QLabel("Text"))
            self.text_edit = QLineEdit(init_text)
            self.text_edit.textChanged.connect(self._update_text)
            controls.addWidget(self.text_edit, 1)
            controls.addWidget(QLabel("Font"))
            self.font_combo = QComboBox()
            self.font_combo.addItems(fonts)
            if init.get("font") in fonts:
                self.font_combo.setCurrentText(init["font"])
            self.font_combo.currentIndexChanged.connect(self._update_text)
            controls.addWidget(self.font_combo)
            controls.addWidget(QLabel("Size"))
            self.font_size = QSpinBox()
            self.font_size.setRange(6, 200)
            self.font_size.setValue(init_size)
            self.font_size.valueChanged.connect(self._update_text)
            controls.addWidget(self.font_size)
            color_btn = QPushButton("Color")
            color_btn.clicked.connect(self._pick_color)
            controls.addWidget(color_btn)

        layout.addLayout(controls)

        hints = {"image": "Drag to move \u2022 drag the blue corner to resize",
                 "text": "Drag the text to position it",
                 "shape": "Drag to move \u2022 drag the blue corner to resize"}
        hint = QLabel(hints.get(mode, ""))
        hint.setStyleSheet("color:#9aa0a6; font-size:11px;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ------------------------------------------------------------------ #
    def _update_shape(self) -> None:
        self.shape_item.shape_type = self.shape_combo.currentData()
        self.shape_item.width = float(self.border_width.value())
        self.shape_item.update()

    def _pick_stroke(self) -> None:
        color = QColorDialog.getColor(self._stroke_color, self, "Line color")
        if color.isValid():
            self._stroke_color = color
            self.shape_item.stroke = color
            self.shape_item.update()

    def _toggle_fill(self, on: bool) -> None:
        self.fill_btn.setEnabled(on)
        if on and self._fill_color is None:
            self._fill_color = QColor(255, 235, 59)
        self.shape_item.fill = self._fill_color if on else None
        self.shape_item.update()

    def _pick_fill(self) -> None:
        base = self._fill_color or QColor(255, 235, 59)
        color = QColorDialog.getColor(base, self, "Fill color")
        if color.isValid():
            self._fill_color = color
            self.shape_item.fill = color
            self.shape_item.update()

    # ------------------------------------------------------------------ #
    def _update_text(self) -> None:
        self.text_item.setPlainText(self.text_edit.text() or " ")
        family_map = {
            "Helvetica": ("Helvetica", False), "Helvetica Bold": ("Helvetica", True),
            "Times": ("Times New Roman", False), "Times Bold": ("Times New Roman", True),
            "Courier": ("Courier New", False), "Courier Bold": ("Courier New", True),
        }
        family, bold = family_map.get(self.font_combo.currentText(), ("Helvetica", False))
        font = QFont(family, self.font_size.value())
        font.setBold(bold)
        self.text_item.setFont(font)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(self._text_color, self, "Text color")
        if color.isValid():
            self._text_color = color
            self.text_item.setDefaultTextColor(color)

    def _on_accept(self) -> None:
        if self._mode == "image":
            r = self.item.scene_rect()
            self.result_rect = QRectF(
                r.x() / self._scale, r.y() / self._scale,
                r.width() / self._scale, r.height() / self._scale)
            self.result_keep_proportion = self.keep_prop.isChecked()
            self.result_opacity = self.opacity.value() / 100.0
        elif self._mode == "shape":
            r = self.shape_item.scene_rect()
            self.result_rect = QRectF(
                r.x() / self._scale, r.y() / self._scale,
                r.width() / self._scale, r.height() / self._scale)
            self.result_shape_type = self.shape_combo.currentData()
            self.result_shape_width = float(self.border_width.value())
            self.result_shape_color = (
                self._stroke_color.redF(), self._stroke_color.greenF(),
                self._stroke_color.blueF())
            if self.fill_check.isChecked() and self._fill_color is not None:
                self.result_shape_fill = (
                    self._fill_color.redF(), self._fill_color.greenF(),
                    self._fill_color.blueF())
            else:
                self.result_shape_fill = None
        else:
            self.result_text = self.text_edit.text()
            if not self.result_text.strip():
                self.reject()
                return
            # Use the text item's on-screen bounding box as the annotation rect.
            br = self.text_item.mapRectToScene(self.text_item.boundingRect())
            pad = 2.0
            self.result_rect = QRectF(
                br.x() / self._scale, br.y() / self._scale,
                (br.width() + pad) / self._scale, (br.height() + pad) / self._scale)
            pos = self.text_item.pos()
            fs = self.font_size.value()
            baseline_y = pos.y() + fs
            self.result_point = QPointF(pos.x() / self._scale, baseline_y / self._scale)
            self.result_fontsize = fs
            self.result_font = self.font_combo.currentText()
            self.result_color = (
                self._text_color.redF(), self._text_color.greenF(),
                self._text_color.blueF())
        self.accept()
