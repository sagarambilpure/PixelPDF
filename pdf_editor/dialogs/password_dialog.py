"""Dialog to unlock a password-protected PDF (with an option to launch recovery)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)


class PasswordDialog(QDialog):
    def __init__(self, filename: str, parent=None, error: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Unlock PDF")
        self.setModal(True)
        self.setMinimumWidth(420)
        self.recover_requested = False

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"<b>{filename}</b> is password protected."))
        layout.addWidget(QLabel("Enter the password to unlock it:"))

        self._edit = QLineEdit()
        self._edit.setEchoMode(QLineEdit.Password)
        self._edit.setPlaceholderText("Password")
        layout.addWidget(self._edit)

        note = QLabel("Either the user (open) password or the owner (permissions) "
                      "password will work.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9aa0a6; font-size:11px;")
        layout.addWidget(note)

        show = QCheckBox("Show password")
        show.toggled.connect(
            lambda on: self._edit.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
        )
        layout.addWidget(show)

        if error:
            err = QLabel(error)
            err.setStyleSheet("color: #ff6b6b;")
            layout.addWidget(err)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        recover_btn = QPushButton("Forgot? Recover\u2026")
        recover_btn.clicked.connect(self._on_recover)
        buttons.addButton(recover_btn, QDialogButtonBox.ActionRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._edit.returnPressed.connect(self.accept)
        self._edit.setFocus()

    def _on_recover(self) -> None:
        self.recover_requested = True
        self.accept()

    def password(self) -> str:
        return self._edit.text()
