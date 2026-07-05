"""Compress-PDF dialog: choose a quality level, preview the result and its
estimated size, then confirm to create a compressed copy."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QRadioButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout,
    QWidget,
)

import fitz


def _human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024:
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} TB"


class _CompressWorker(QThread):
    done = Signal(bytes, int)  # compressed bytes, quality
    failed = Signal(str)

    def __init__(self, model, quality: int, parent=None):
        super().__init__(parent)
        self.model = model
        self.quality = quality

    def run(self) -> None:
        try:
            data = self.model.make_compressed_bytes(self.quality)
            self.done.emit(data, self.quality)
        except Exception as exc:  # pragma: no cover - defensive
            self.failed.emit(str(exc))


class CompressDialog(QDialog):
    PRESETS = [
        ("Maximum quality (light compression)", 85),
        ("High quality", 70),
        ("Balanced", 55),
        ("Small size", 35),
        ("Smallest (lowest quality)", 20),
    ]

    def __init__(self, model, original_size: int, parent=None):
        super().__init__(parent)
        self.model = model
        self.original_size = original_size
        self.result_bytes: Optional[bytes] = None
        self._worker: Optional[_CompressWorker] = None

        self.setWindowTitle("Compress PDF")
        self.setModal(True)
        self.resize(760, 820)

        root = QVBoxLayout(self)
        head = QLabel(
            f"Original size: <b>{_human_size(original_size)}</b>. "
            "Pick a quality level, preview the first page, then compress.")
        head.setWordWrap(True)
        root.addWidget(head)

        # Presets.
        preset_row = QHBoxLayout()
        self.group = QButtonGroup(self)
        for i, (label, q) in enumerate(self.PRESETS):
            rb = QRadioButton(label)
            rb.setProperty("quality", q)
            if i == 2:
                rb.setChecked(True)
            self.group.addButton(rb)
            preset_row.addWidget(rb)
            rb.toggled.connect(self._on_preset)
        root.addLayout(preset_row)

        # Fine slider.
        slider_row = QHBoxLayout()
        slider_row.addWidget(QLabel("Quality"))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(5, 100)
        self.slider.setValue(55)
        self.slider.valueChanged.connect(self._on_slider)
        slider_row.addWidget(self.slider, 1)
        self.qlabel = QLabel("55%")
        slider_row.addWidget(self.qlabel)
        root.addLayout(slider_row)

        # Page selector for the preview.
        page_row = QHBoxLayout()
        page_row.addWidget(QLabel("Preview page"))
        self.prev_page = QPushButton("\u25C0")
        self.prev_page.setFixedWidth(36)
        self.prev_page.clicked.connect(lambda: self._step_page(-1))
        self.page_spin = QSpinBox()
        self.page_spin.setRange(1, max(1, model.page_count))
        self.page_spin.setValue(1)
        self.page_spin.valueChanged.connect(lambda _: self._do_preview())
        self.next_page = QPushButton("\u25B6")
        self.next_page.setFixedWidth(36)
        self.next_page.clicked.connect(lambda: self._step_page(1))
        page_row.addWidget(self.prev_page)
        page_row.addWidget(self.page_spin)
        page_row.addWidget(self.next_page)
        page_row.addWidget(QLabel(f"of {model.page_count}"))
        page_row.addStretch(1)
        root.addLayout(page_row)

        # Preview.
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAlignment(Qt.AlignCenter)
        self.preview = QLabel("Click Preview to see the compressed quality")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("color:#6b6e72;")
        self.scroll.setWidget(self.preview)
        root.addWidget(self.scroll, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setVisible(False)
        root.addWidget(self.progress)
        self.status = QLabel("")
        self.status.setStyleSheet("color:#9aa0a6;")
        root.addWidget(self.status)

        btns = QHBoxLayout()
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._do_preview)
        self.compress_btn = QPushButton("Compress & Add")
        self.compress_btn.setObjectName("accent")
        self.compress_btn.clicked.connect(self._do_compress)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(self.preview_btn)
        btns.addStretch(1)
        btns.addWidget(cancel)
        btns.addWidget(self.compress_btn)
        root.addLayout(btns)

    # ------------------------------------------------------------------ #
    def quality(self) -> int:
        return self.slider.value()

    def _on_preset(self, checked: bool) -> None:
        if not checked:
            return
        btn = self.group.checkedButton()
        if btn is not None:
            self.slider.blockSignals(True)
            self.slider.setValue(int(btn.property("quality")))
            self.slider.blockSignals(False)
            self.qlabel.setText(f"{self.slider.value()}%")

    def _on_slider(self, value: int) -> None:
        self.qlabel.setText(f"{value}%")

    def _busy(self, on: bool, text: str = "") -> None:
        self.progress.setVisible(on)
        self.preview_btn.setEnabled(not on)
        self.compress_btn.setEnabled(not on)
        self.status.setText(text)

    # ------------------------------------------------------------------ #
    def _step_page(self, delta: int) -> None:
        self.page_spin.setValue(
            max(1, min(self.model.page_count, self.page_spin.value() + delta)))

    def _do_preview(self) -> None:
        """Preview just the selected page (fast) at the chosen quality."""
        index = self.page_spin.value() - 1
        quality = self.quality()
        try:
            jpg = self.model.compressed_page_jpeg(index, quality)
        except Exception as exc:
            self.status.setText(f"Preview failed: {exc}")
            return
        img = QImage.fromData(jpg, "JPG")
        if img.isNull():
            self.status.setText("Preview unavailable")
            return
        avail = max(200, self.scroll.viewport().width() - 24)
        pm = QPixmap.fromImage(img)
        if pm.width() > avail:
            pm = pm.scaledToWidth(avail, Qt.SmoothTransformation)
        self.preview.setPixmap(pm)
        self.preview.resize(pm.size())
        self.status.setText(
            f"Page {index + 1} preview at {quality}% \u2022 "
            f"this page \u2248 {_human_size(len(jpg))} (whole file will be re-encoded "
            "at this quality)")

    def _show_preview(self, data: bytes, quality: int) -> None:
        self._busy(False)
        size = len(data)
        pct = (1 - size / self.original_size) * 100 if self.original_size else 0
        self.status.setText(
            f"Estimated size at {quality}%: <b>{_human_size(size)}</b> "
            f"({pct:.0f}% smaller than original)")

    def _do_compress(self) -> None:
        self._busy(True, "Compressing\u2026")
        self._worker = _CompressWorker(self.model, self.quality(), self)
        self._worker.done.connect(self._on_compressed)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_compressed(self, data: bytes, quality: int) -> None:
        self._busy(False)
        self.result_bytes = data
        self.accept()

    def _on_failed(self, message: str) -> None:
        self._busy(False)
        self.status.setText(f"Failed: {message}")
