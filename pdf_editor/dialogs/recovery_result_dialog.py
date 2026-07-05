"""Shown after a password is found (or entered) so the user can copy it, unlock
the PDF for editing, or save a decrypted copy to a NEW file (never overwriting
the original)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)


class RecoveryResultDialog(QDialog):
    # Result actions.
    UNLOCK = "unlock"
    SAVE_COPY = "save_copy"

    def __init__(self, filename: str, password: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Password recovered")
        self.setModal(True)
        self.setMinimumWidth(460)
        self.password = password
        self.result_action = None

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            f"The password for <b>{filename}</b> was found. "
            "Nothing has been changed on disk."))

        pw_row = QHBoxLayout()
        pw_row.addWidget(QLabel("Password:"))
        self.pw_field = QLineEdit(password)
        self.pw_field.setReadOnly(True)
        self.pw_field.setStyleSheet("font-weight:600;")
        pw_row.addWidget(self.pw_field, 1)
        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(self._copy)
        pw_row.addWidget(copy_btn)
        layout.addLayout(pw_row)

        info = QLabel(
            "Choose what to do next:\n"
            "\u2022 Unlock in editor \u2014 open it here so you can view/edit "
            "(the original file stays encrypted).\n"
            "\u2022 Save unlocked copy \u2014 write a new, password-free PDF to a "
            "location you pick (never overwrites the original).")
        info.setWordWrap(True)
        info.setStyleSheet("color:#9aa0a6; font-size:12px;")
        layout.addWidget(info)

        btns = QHBoxLayout()
        unlock_btn = QPushButton("Unlock in editor")
        unlock_btn.clicked.connect(self._do_unlock)
        save_btn = QPushButton("Save unlocked copy\u2026")
        save_btn.setObjectName("accent")
        save_btn.clicked.connect(self._do_save)
        close_btn = QPushButton("Just show me the password")
        close_btn.clicked.connect(self.reject)
        btns.addWidget(unlock_btn)
        btns.addWidget(save_btn)
        btns.addStretch(1)
        btns.addWidget(close_btn)
        layout.addLayout(btns)

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.password)

    def _do_unlock(self) -> None:
        self.result_action = self.UNLOCK
        self.accept()

    def _do_save(self) -> None:
        self.result_action = self.SAVE_COPY
        self.accept()
