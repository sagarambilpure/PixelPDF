"""Helpers to render PyMuPDF pages into Qt images/pixmaps."""
from __future__ import annotations

import fitz
from PySide6.QtGui import QImage, QPixmap


def render_qimage(page: "fitz.Page", zoom: float = 1.0) -> QImage:
    """Render a page to a detached RGB ``QImage`` at the given zoom factor."""
    matrix = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=matrix, alpha=False, colorspace=fitz.csRGB)
    image = QImage(
        pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888
    )
    # Copy so the image owns its buffer once ``pix`` is garbage collected.
    return image.copy()


def render_pixmap(page: "fitz.Page", zoom: float = 1.0) -> QPixmap:
    return QPixmap.fromImage(render_qimage(page, zoom))


def zoom_for_width(page: "fitz.Page", target_px: int) -> float:
    """Compute a zoom factor so the rendered page is ~``target_px`` wide."""
    width = page.rect.width or 1.0
    return max(0.05, target_px / width)
