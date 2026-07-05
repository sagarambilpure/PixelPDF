"""Dialog to set a password (encrypt) when saving a PDF."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel,
    QLineEdit, QVBoxLayout,
)


class EncryptDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Protect with password")
        self.setModal(True)
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Set a password to encrypt the saved PDF (AES-256)."))

        info = QLabel(
            "<b>User password</b> \u2013 required to <i>open and view</i> the PDF.<br>"
            "<b>Owner password</b> \u2013 controls <i>permissions</i> (printing, copying, "
            "editing) and can bypass those restrictions. Leave it blank to reuse the "
            "user password.<br><span style='color:#9aa0a6'>Either password will open "
            "the file; the owner password additionally unlocks full permissions.</span>")
        info.setWordWrap(True)
        info.setStyleSheet("background:#2b2d31; border:1px solid #3c3f45; "
                           "border-radius:8px; padding:8px; font-size:12px;")
        layout.addWidget(info)

        form = QFormLayout()
        self.user_pw = QLineEdit()
        self.user_pw.setEchoMode(QLineEdit.Password)
        self.user_pw.setToolTip("Needed to open the document.")
        self.confirm_pw = QLineEdit()
        self.confirm_pw.setEchoMode(QLineEdit.Password)
        self.owner_pw = QLineEdit()
        self.owner_pw.setEchoMode(QLineEdit.Password)
        self.owner_pw.setToolTip("Controls permissions; can bypass restrictions.")
        self.owner_pw.setPlaceholderText("Optional \u2014 defaults to the user password")
        form.addRow("User password:", self.user_pw)
        form.addRow("Confirm:", self.confirm_pw)
        form.addRow("Owner password:", self.owner_pw)
        layout.addLayout(form)

        show = QCheckBox("Show passwords")
        show.toggled.connect(self._toggle_echo)
        layout.addWidget(show)

        perms = QGroupBox("Permissions (when opened with the user password)")
        pl = QVBoxLayout(perms)
        self.allow_print = QCheckBox("Allow printing")
        self.allow_copy = QCheckBox("Allow copying text/graphics")
        self.allow_modify = QCheckBox("Allow modifying / annotating")
        for cb in (self.allow_print, self.allow_copy, self.allow_modify):
            cb.setChecked(True)
            pl.addWidget(cb)
        layout.addWidget(perms)

        self.error = QLabel("")
        self.error.setStyleSheet("color:#ff6b6b;")
        layout.addWidget(self.error)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _toggle_echo(self, on: bool) -> None:
        mode = QLineEdit.Normal if on else QLineEdit.Password
        for edit in (self.user_pw, self.confirm_pw, self.owner_pw):
            edit.setEchoMode(mode)

    def _on_accept(self) -> None:
        if not self.user_pw.text():
            self.error.setText("Please enter a password.")
            return
        if self.user_pw.text() != self.confirm_pw.text():
            self.error.setText("Passwords do not match.")
            return
        self.accept()

    def config(self) -> dict:
        return {
            "user_password": self.user_pw.text(),
            "owner_password": self.owner_pw.text(),
            "allow_printing": self.allow_print.isChecked(),
            "allow_copy": self.allow_copy.isChecked(),
            "allow_modify": self.allow_modify.isChecked(),
        }
