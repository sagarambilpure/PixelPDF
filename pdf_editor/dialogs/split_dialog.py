"""Dialog to split a PDF into multiple files."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QRadioButton, QSpinBox, QVBoxLayout,
)


class SplitDialog(QDialog):
    def __init__(self, page_count: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Split PDF")
        self.setModal(True)
        self.setMinimumWidth(440)
        self.page_count = page_count

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"This PDF has <b>{page_count}</b> pages."))

        self.group = QButtonGroup(self)
        self.rb_each = QRadioButton("One file per page")
        self.rb_chunks = QRadioButton("Every N pages")
        self.rb_ranges = QRadioButton("Custom ranges (e.g. 1-3, 4-4, 5-10)")
        self.rb_each.setChecked(True)
        for rb in (self.rb_each, self.rb_chunks, self.rb_ranges):
            self.group.addButton(rb)
            layout.addWidget(rb)

        chunk_row = QHBoxLayout()
        chunk_row.addWidget(QLabel("N ="))
        self.chunk_size = QSpinBox()
        self.chunk_size.setRange(1, max(1, page_count))
        self.chunk_size.setValue(1)
        chunk_row.addWidget(self.chunk_size)
        chunk_row.addStretch(1)
        layout.addLayout(chunk_row)

        self.ranges_edit = QLineEdit()
        self.ranges_edit.setPlaceholderText("1-3, 4, 5-10")
        layout.addWidget(self.ranges_edit)

        out_row = QHBoxLayout()
        self.out_dir = QLineEdit()
        self.out_dir.setPlaceholderText("Output folder")
        browse = QPushButton("Browse\u2026")
        browse.clicked.connect(self._browse)
        out_row.addWidget(self.out_dir)
        out_row.addWidget(browse)
        layout.addLayout(out_row)

        self.error = QLabel("")
        self.error.setStyleSheet("color:#ff6b6b;")
        layout.addWidget(self.error)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select output folder")
        if path:
            self.out_dir.setText(path)

    def _parse_ranges(self):
        ranges = []
        for token in self.ranges_edit.text().split(","):
            token = token.strip()
            if not token:
                continue
            if "-" in token:
                a, b = token.split("-", 1)
                ranges.append((int(a), int(b)))
            else:
                ranges.append((int(token), int(token)))
        return ranges

    def _on_accept(self) -> None:
        if not self.out_dir.text().strip():
            self.error.setText("Please choose an output folder.")
            return
        if self.rb_ranges.isChecked():
            try:
                if not self._parse_ranges():
                    raise ValueError
            except ValueError:
                self.error.setText("Invalid ranges. Use formats like 1-3, 4, 5-10.")
                return
        self.accept()

    def config(self) -> dict:
        if self.rb_each.isChecked():
            mode = "each"
        elif self.rb_chunks.isChecked():
            mode = "chunks"
        else:
            mode = "ranges"
        return {
            "mode": mode,
            "size": self.chunk_size.value(),
            "ranges": self._parse_ranges() if mode == "ranges" else None,
            "out_dir": self.out_dir.text().strip(),
        }
