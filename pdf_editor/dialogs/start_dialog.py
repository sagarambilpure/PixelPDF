"""Shown when the user picks 'Edit PDF' with an empty session, so they can
choose how to start: open a PDF, start blank, or start from images."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QVBoxLayout,
)


class _Choice(QFrame):
    def __init__(self, emoji: str, title: str, subtitle: str, on_click):
        super().__init__()
        self.setObjectName("choice")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(
            "#choice { background:#2b2d31; border:1px solid #3c3f45; border-radius:10px; }"
            "#choice:hover { background:#33363c; border:1px solid #4285f4; }")
        self._on_click = on_click
        row = QHBoxLayout(self)
        row.setContentsMargins(16, 12, 16, 12)
        icon = QLabel(emoji)
        icon.setStyleSheet("font-size:22px; border:none;")
        row.addWidget(icon)
        text = QVBoxLayout()
        t = QLabel(title)
        t.setStyleSheet("font-weight:700; font-size:15px; color:#e2e3e5; border:none;")
        s = QLabel(subtitle)
        s.setStyleSheet("color:#9aa0a6; font-size:12px; border:none;")
        s.setWordWrap(True)
        text.addWidget(t)
        text.addWidget(s)
        row.addLayout(text, 1)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self._on_click()
        super().mouseReleaseEvent(event)


class StartDialog(QDialog):
    OPEN_PDF = "open_pdf"
    BLANK = "blank"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Start editing")
        self.setModal(True)
        self.setMinimumWidth(460)
        self.choice = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>How would you like to start?</b>"))
        layout.addSpacing(4)

        layout.addWidget(_Choice(
            "\U0001F4C4", "Open PDF file(s)",
            "Pick one or more existing PDFs to edit or merge",
            lambda: self._pick(self.OPEN_PDF)))
        layout.addWidget(_Choice(
            "\u2795", "Start with a blank page",
            "Create a new empty PDF (A4) \u2014 you can then add images, text and more",
            lambda: self._pick(self.BLANK)))

    def _pick(self, choice: str) -> None:
        self.choice = choice
        self.accept()
