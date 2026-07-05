"""Dialog to re-edit or delete text previously added to a page."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout,
)
from PySide6.QtCore import Qt

FONTS = ["Helvetica", "Helvetica Bold", "Times", "Times Bold",
         "Courier", "Courier Bold"]


class TextManagerDialog(QDialog):
    def __init__(self, items, parent=None, allow_add: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Edit text on page")
        self.setModal(True)
        self.setMinimumWidth(460)
        self._items = items
        self.result_action = None
        self.selected_item = None
        self.new_text = ""
        self.new_font = "Helvetica"
        self.new_fontsize = 18
        self.new_color = (0, 0, 0)
        self._color = QColor(0, 0, 0)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Select a text item to edit or delete:"))

        self.list = QListWidget()
        for it in items:
            preview = (it["text"][:50] + "\u2026") if len(it["text"]) > 50 else it["text"]
            QListWidgetItem(f"{preview or '(empty)'}", self.list)
        self.list.currentRowChanged.connect(self._on_select)
        layout.addWidget(self.list)

        row = QHBoxLayout()
        self.text_edit = QLineEdit()
        row.addWidget(QLabel("Text"))
        row.addWidget(self.text_edit, 1)
        layout.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Font"))
        self.font_combo = QComboBox()
        self.font_combo.addItems(FONTS)
        row2.addWidget(self.font_combo)
        row2.addWidget(QLabel("Size"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(6, 200)
        self.size_spin.setValue(18)
        row2.addWidget(self.size_spin)
        self.color_btn = QPushButton("Color")
        self.color_btn.clicked.connect(self._pick_color)
        row2.addWidget(self.color_btn)
        row2.addStretch(1)
        layout.addLayout(row2)

        btns = QHBoxLayout()
        self.update_btn = QPushButton("Update")
        self.update_btn.setObjectName("accent")
        self.update_btn.clicked.connect(self._do_update)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("danger")
        self.delete_btn.clicked.connect(self._do_delete)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(self.update_btn)
        btns.addWidget(self.delete_btn)
        if allow_add:
            add_btn = QPushButton("\u2795 Add new text")
            add_btn.clicked.connect(self._do_add)
            btns.addWidget(add_btn)
        btns.addStretch(1)
        btns.addWidget(cancel)
        layout.addLayout(btns)

        if items:
            self.list.setCurrentRow(0)

    def _do_add(self) -> None:
        self.result_action = "add"
        self.accept()

    def _on_select(self, row: int) -> None:
        if row < 0 or row >= len(self._items):
            return
        it = self._items[row]
        self.text_edit.setText(it["text"])
        if it["font"] in FONTS:
            self.font_combo.setCurrentText(it["font"])
        self.size_spin.setValue(int(it["fontsize"]))
        c = it["color"]
        self._color = QColor(int(c[0] * 255), int(c[1] * 255), int(c[2] * 255))

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(self._color, self, "Text color")
        if color.isValid():
            self._color = color

    def _current(self):
        row = self.list.currentRow()
        if row < 0 or row >= len(self._items):
            return None
        return self._items[row]

    def _do_update(self) -> None:
        item = self._current()
        if item is None:
            return
        self.selected_item = item
        self.result_action = "update"
        self.new_text = self.text_edit.text()
        self.new_font = self.font_combo.currentText()
        self.new_fontsize = self.size_spin.value()
        self.new_color = (self._color.redF(), self._color.greenF(), self._color.blueF())
        self.accept()

    def _do_delete(self) -> None:
        item = self._current()
        if item is None:
            return
        self.selected_item = item
        self.result_action = "delete"
        self.accept()
