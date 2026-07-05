"""Incremental, main-thread thumbnail renderer.

PyMuPDF documents are not thread-safe, so rather than rendering thumbnails on a
background thread we render them one page per event-loop iteration using a
zero-delay timer. This keeps the UI responsive without sharing the document
across threads.
"""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QPixmap

from pdf_editor.core import rendering
from pdf_editor.core.pdf_model import PdfDocumentModel


class ThumbnailLoader(QObject):
    thumbnailReady = Signal(int, QPixmap)  # page index, pixmap
    finished = Signal()

    def __init__(self, target_px: int = 150, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.target_px = target_px
        self._model: Optional[PdfDocumentModel] = None
        self._queue: List[int] = []
        self._timer = QTimer(self)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self._render_next)
        self._running = False

    def start(self, model: PdfDocumentModel, indices: Optional[List[int]] = None) -> None:
        self.stop()
        self._model = model
        if indices is None:
            indices = list(range(model.page_count))
        self._queue = list(indices)
        if not self._queue or not model.unlocked:
            self.finished.emit()
            return
        self._running = True
        self._timer.start()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()
        self._queue = []

    def _render_next(self) -> None:
        if not self._running or self._model is None:
            self._timer.stop()
            return
        if not self._queue:
            self._timer.stop()
            self._running = False
            self.finished.emit()
            return
        index = self._queue.pop(0)
        try:
            page = self._model.page(index)
            zoom = rendering.zoom_for_width(page, self.target_px)
            pixmap = rendering.render_pixmap(page, zoom)
            self.thumbnailReady.emit(index, pixmap)
        except Exception:
            # Skip pages that fail to render (e.g. transient state during edits).
            pass
