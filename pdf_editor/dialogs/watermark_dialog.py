"""Dialog to add a text watermark/stamp to pages."""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QSpinBox, QVBoxLayout,
)
from PySide6.QtCore import Qt


class WatermarkDialog(QDialog):
    def __init__(self, has_selection: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add watermark")
        self.setModal(True)
        self.setMinimumWidth(420)
        self._color = QColor(128, 128, 128)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.text = QLineEdit("CONFIDENTIAL")
        form.addRow("Text:", self.text)

        self.font_size = QSpinBox()
        self.font_size.setRange(8, 300)
        self.font_size.setValue(60)
        form.addRow("Font size:", self.font_size)

        self.angle = QSpinBox()
        self.angle.setRange(-180, 180)
        self.angle.setValue(45)
        form.addRow("Angle (\u00b0):", self.angle)

        opacity_row = QHBoxLayout()
        self.opacity = QSlider(Qt.Horizontal)
        self.opacity.setRange(5, 100)
        self.opacity.setValue(30)
        self.opacity_label = QLabel("30%")
        self.opacity.valueChanged.connect(lambda v: self.opacity_label.setText(f"{v}%"))
        opacity_row.addWidget(self.opacity)
        opacity_row.addWidget(self.opacity_label)
        form.addRow("Opacity:", opacity_row)

        color_row = QHBoxLayout()
        self.color_btn = QPushButton("Choose color\u2026")
        self.color_swatch = QLabel()
        self.color_swatch.setFixedSize(28, 20)
        self._update_swatch()
        self.color_btn.clicked.connect(self._pick_color)
        color_row.addWidget(self.color_btn)
        color_row.addWidget(self.color_swatch)
        color_row.addStretch(1)
        form.addRow("Color:", color_row)

        self.scope = QComboBox()
        if has_selection:
            self.scope.addItem("Selected pages", "selected")
        self.scope.addItem("All pages", "all")
        form.addRow("Apply to:", self.scope)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(self._color, self, "Watermark color")
        if color.isValid():
            self._color = color
            self._update_swatch()

    def _update_swatch(self) -> None:
        self.color_swatch.setStyleSheet(
            f"background:{self._color.name()}; border:1px solid #555; border-radius:3px;")

    def config(self) -> dict:
        return {
            "text": self.text.text(),
            "fontsize": self.font_size.value(),
            "angle": float(self.angle.value()),
            "opacity": self.opacity.value() / 100.0,
            "color": (self._color.redF(), self._color.greenF(), self._color.blueF()),
            "scope": self.scope.currentData(),
        }
