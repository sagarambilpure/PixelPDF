"""Right panel: a larger preview of the currently selected page, with zoom."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from pdf_editor.core import rendering
from pdf_editor.core.pdf_model import PdfDocumentModel


class PreviewWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._model: Optional[PdfDocumentModel] = None
        self._index: int = -1
        self._zoom = 1.0
        self._fit = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        bar = QHBoxLayout()
        self.title = QLabel("Preview")
        self.title.setStyleSheet("color:#9aa0a6; font-weight:600;")
        bar.addWidget(self.title)
        bar.addStretch(1)
        zoom_out = QPushButton("\u2212")
        zoom_in = QPushButton("+")
        fit = QPushButton("Fit")
        for b in (zoom_out, zoom_in, fit):
            b.setFixedSize(30, 26)
        fit.setFixedWidth(44)
        zoom_out.clicked.connect(lambda: self._change_zoom(0.8))
        zoom_in.clicked.connect(lambda: self._change_zoom(1.25))
        fit.clicked.connect(self._fit_page)
        bar.addWidget(zoom_out)
        bar.addWidget(zoom_in)
        bar.addWidget(fit)
        layout.addLayout(bar)

        self.scroll = QScrollArea()
        # Not resizable: the label is sized to the pixmap so zoom produces
        # scrollbars and the image can grow beyond the viewport.
        self.scroll.setWidgetResizable(False)
        self.scroll.setAlignment(Qt.AlignCenter)
        self.image = QLabel("Select a page to preview")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setStyleSheet("color:#6b6e72;")
        self.scroll.setWidget(self.image)
        layout.addWidget(self.scroll)

        # Enable click-and-drag panning with the mouse.
        self._panning = False
        self._pan_start = None
        self.scroll.viewport().installEventFilter(self)
        self.scroll.viewport().setCursor(Qt.OpenHandCursor)

    # ------------------------------------------------------------------ #
    def eventFilter(self, obj, event):  # noqa: N802 (Qt override)
        from PySide6.QtCore import QEvent
        if obj is self.scroll.viewport():
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self._panning = True
                self._pan_start = event.position().toPoint()
                self.scroll.viewport().setCursor(Qt.ClosedHandCursor)
                return True
            if event.type() == QEvent.MouseMove and self._panning and self._pan_start is not None:
                delta = event.position().toPoint() - self._pan_start
                self._pan_start = event.position().toPoint()
                h = self.scroll.horizontalScrollBar()
                v = self.scroll.verticalScrollBar()
                h.setValue(h.value() - delta.x())
                v.setValue(v.value() - delta.y())
                return True
            if event.type() == QEvent.MouseButtonRelease and event.button() == Qt.LeftButton:
                self._panning = False
                self.scroll.viewport().setCursor(Qt.OpenHandCursor)
                return True
        return super().eventFilter(obj, event)

    # ------------------------------------------------------------------ #
    def show_page(self, model: Optional[PdfDocumentModel], index: int) -> None:
        self._model = model
        self._index = index
        if model is None or not model.unlocked or index < 0 or index >= model.page_count:
            self.image.clear()
            self.image.setText("Select a page to preview")
            self.image.resize(self.scroll.viewport().size())
            self.title.setText("Preview")
            return
        self.title.setText(f"Page {index + 1} of {model.page_count}")
        if self._fit:
            self._fit_page()
        else:
            self._render()

    def clear(self) -> None:
        self._model = None
        self._index = -1
        self.image.clear()
        self.image.setText("Select a page to preview")
        self.image.resize(self.scroll.viewport().size())
        self.title.setText("Preview")

    # ------------------------------------------------------------------ #
    def _render(self) -> None:
        if self._model is None or self._index < 0:
            return
        try:
            page = self._model.page(self._index)
            pixmap = rendering.render_pixmap(page, self._zoom)
        except Exception:
            return
        self.image.setText("")
        self.image.setPixmap(pixmap)
        self.image.resize(pixmap.size())

    def _change_zoom(self, factor: float) -> None:
        if self._model is None:
            return
        self._fit = False
        self._zoom = max(0.1, min(6.0, self._zoom * factor))
        self._render()

    def _fit_page(self) -> None:
        if self._model is None or self._index < 0:
            return
        self._fit = True
        try:
            page = self._model.page(self._index)
        except Exception:
            return
        avail = max(120, self.scroll.viewport().width() - 24)
        self._zoom = rendering.zoom_for_width(page, avail)
        self._render()
