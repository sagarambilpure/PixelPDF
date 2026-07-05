"""Left-hand panel listing the PDFs loaded in a session.

Supports drag-and-drop reordering (which defines merge order) and shows an
inline **Unlock** button beside any password-protected document.
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QStyle, QVBoxLayout, QWidget,
)


class _PdfRow(QWidget):
    def __init__(self, model, on_unlock, on_remove):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 6, 4)
        layout.setSpacing(6)

        icon = QLabel("\U0001F513" if model.unlocked else "\U0001F512")
        icon.setFixedWidth(18)
        if not model.unlocked:
            icon.setStyleSheet("color:#ffb300;")
        layout.addWidget(icon)

        text = QVBoxLayout()
        text.setSpacing(0)
        name = QLabel(model.name)
        name.setStyleSheet("font-weight:600;")
        name.setToolTip(model.name)
        name.setMaximumWidth(200)
        metrics = name.fontMetrics()
        name.setText(metrics.elidedText(model.name, Qt.ElideMiddle, 190))
        sub = QLabel(
            f"{model.page_count} pages" if model.unlocked else "locked \u2014 password required"
        )
        sub.setStyleSheet("color:#9aa0a6; font-size:11px;")
        text.addWidget(name)
        text.addWidget(sub)
        layout.addLayout(text)
        layout.addStretch(1)

        if not model.unlocked:
            unlock = QPushButton("Unlock")
            unlock.setObjectName("accent")
            unlock.setFixedHeight(26)
            unlock.clicked.connect(lambda: on_unlock(model))
            layout.addWidget(unlock)

        remove = QPushButton()
        remove.setIcon(self.style().standardIcon(QStyle.SP_DialogCloseButton))
        remove.setFixedSize(26, 26)
        remove.setToolTip("Remove from session")
        remove.setCursor(Qt.PointingHandCursor)
        remove.clicked.connect(lambda: on_remove(model))
        layout.addWidget(remove)


class PdfListWidget(QListWidget):
    pdfSelected = Signal(object)
    unlockRequested = Signal(object)
    removeRequested = Signal(object)

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setSpacing(3)
        self.setUniformItemSizes(False)
        self.model().rowsMoved.connect(lambda *a: QTimer.singleShot(0, self._apply_order))
        self.currentItemChanged.connect(self._on_current_changed)

    # ------------------------------------------------------------------ #
    def current_model(self):
        item = self.currentItem()
        if item is None:
            return None
        return self.session.find_by_uid(item.data(Qt.UserRole))

    def selected_models(self):
        models = []
        for item in self.selectedItems():
            model = self.session.find_by_uid(item.data(Qt.UserRole))
            if model is not None:
                models.append(model)
        return models

    def _current_uid(self):
        item = self.currentItem()
        return item.data(Qt.UserRole) if item else None

    def rebuild(self, select_uid=None) -> None:
        keep_uid = select_uid if select_uid is not None else self._current_uid()
        self.blockSignals(True)
        self.clear()
        for model in self.session.documents:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, model.uid)
            item.setSizeHint(QSize(0, 52))
            self.addItem(item)
            row = _PdfRow(model, self._emit_unlock, self._emit_remove)
            self.setItemWidget(item, row)
        self.blockSignals(False)
        if keep_uid is not None:
            self._select_uid(keep_uid)
        elif self.count():
            self.setCurrentRow(0)

    def _select_uid(self, uid) -> None:
        for i in range(self.count()):
            if self.item(i).data(Qt.UserRole) == uid:
                self.setCurrentRow(i)
                return

    def _apply_order(self) -> None:
        uid_order = [self.item(i).data(Qt.UserRole) for i in range(self.count())]
        self.session.reorder(uid_order)
        self.rebuild()

    def _on_current_changed(self, current, _previous) -> None:
        if current is not None:
            model = self.session.find_by_uid(current.data(Qt.UserRole))
            if model is not None:
                self.pdfSelected.emit(model)

    def _emit_unlock(self, model) -> None:
        self.unlockRequested.emit(model)

    def _emit_remove(self, model) -> None:
        self.removeRequested.emit(model)
