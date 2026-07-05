"""Welcome / action launcher shown when a session has no PDF open.

Presents large, friendly action cards ("select what you want to do") that map to
the main workflows: edit, merge, unlock, brute-force recovery, split, sign,
images\u2192PDF.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)

# (key, emoji, title, subtitle)
ACTIONS = [
    ("edit", "\u270F\uFE0F", "Edit PDF",
     "Open a PDF (or start blank / from images), then reorder pages, add text / "
     "images / shapes / drawings, crop, rotate, merge, split, sign, watermark"),
    ("recover", "\U0001F510", "Unlock by Brute Force",
     "Recover a forgotten password of a locked PDF you own "
     "(multi-threaded brute force / dictionary)"),
]


class _Card(QFrame):
    clicked = Signal(str)

    def __init__(self, key: str, emoji: str, title: str, subtitle: str):
        super().__init__()
        self._key = key
        self.setObjectName("card")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedSize(300, 170)
        self.setStyleSheet(
            "#card { background:#2b2d31; border:1px solid #3c3f45; border-radius:12px; }"
            "#card:hover { background:#33363c; border:1px solid #4285f4; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        top = QLabel(f"{emoji}  {title}")
        top.setStyleSheet("font-size:16px; font-weight:700; color:#e2e3e5;")
        sub = QLabel(subtitle)
        sub.setWordWrap(True)
        sub.setStyleSheet("color:#9aa0a6; font-size:12px;")
        layout.addWidget(top)
        layout.addWidget(sub)
        layout.addStretch(1)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit(self._key)
        super().mouseReleaseEvent(event)


class WelcomeWidget(QScrollArea):
    actionTriggered = Signal(str)
    resumeRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(40, 36, 40, 36)

        # Resume banner (shown only when a session already has PDFs open).
        self.resume_bar = QWidget()
        self.resume_bar.setStyleSheet(
            "background:#26333f; border:1px solid #2f6df6; border-radius:10px;")
        rb = QHBoxLayout(self.resume_bar)
        rb.setContentsMargins(16, 10, 16, 10)
        rb_label = QLabel("You have work open in this session.")
        rb_label.setStyleSheet("color:#e2e3e5; font-weight:600; border:none;")
        rb.addWidget(rb_label)
        rb.addStretch(1)
        resume_btn = QPushButton("\u2039 Continue editing")
        resume_btn.setObjectName("accent")
        resume_btn.clicked.connect(self.resumeRequested.emit)
        rb.addWidget(resume_btn)
        outer.addWidget(self.resume_bar)
        self.resume_bar.setVisible(False)
        outer.addSpacing(10)

        title = QLabel("What would you like to do?")
        title.setStyleSheet("font-size:26px; font-weight:800; color:#e2e3e5;")
        subtitle = QLabel(
            "A fully local PDF editor \u2014 nothing leaves your machine. "
            "Pick an action, or just drag a PDF anywhere into the window.")
        subtitle.setStyleSheet("color:#9aa0a6; font-size:13px;")
        subtitle.setWordWrap(True)
        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addSpacing(20)

        grid = QGridLayout()
        grid.setSpacing(16)
        for i, (key, emoji, t, s) in enumerate(ACTIONS):
            card = _Card(key, emoji, t, s)
            card.clicked.connect(self.actionTriggered.emit)
            grid.addWidget(card, i // 3, i % 3)
        grid_wrap = QWidget()
        grid_wrap.setLayout(grid)
        outer.addWidget(grid_wrap, 0, Qt.AlignLeft)
        outer.addStretch(1)

        self.setWidget(container)

    def set_has_session(self, has_session: bool) -> None:
        self.resume_bar.setVisible(has_session)

