"""Center panel: a grid of page thumbnails with drag-to-reorder and multi-select.

Invariant maintained here: the item at visual row *r* always maps to page index
*r* of the underlying document. After any reorder we re-apply the permutation to
the document and re-index the items so this stays true.

Reordering is handled with an explicit ``dropEvent`` (rather than relying on
Qt's ``rowsMoved`` in IconMode, which is unreliable for drops *between* items).
"""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem

from pdf_editor.core.pdf_model import PdfDocumentModel
from pdf_editor.workers.thumbnail_loader import ThumbnailLoader

_STORED_INDEX = Qt.UserRole
_RENDERED = Qt.UserRole + 1


def _placeholder(width: int, height: int) -> QPixmap:
    pix = QPixmap(width, height)
    pix.fill(QColor(58, 60, 64))
    return pix


class PageGridWidget(QListWidget):
    orderChanged = Signal()
    pageActivated = Signal(int)
    selectionChangedSig = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model: Optional[PdfDocumentModel] = None
        self._thumb_px = 150

        self.setViewMode(QListWidget.IconMode)
        self.setResizeMode(QListWidget.Adjust)
        self.setMovement(QListWidget.Static)  # we handle moves ourselves
        self.setFlow(QListWidget.LeftToRight)
        self.setWrapping(True)
        self.setSpacing(10)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDefaultDropAction(Qt.MoveAction)
        self.setDropIndicatorShown(True)
        self.setUniformItemSizes(True)
        self._apply_icon_size()

        self._loader = ThumbnailLoader(self._thumb_px, self)
        self._loader.thumbnailReady.connect(self._on_thumb)

        self.itemDoubleClicked.connect(
            lambda item: self.pageActivated.emit(item.data(_STORED_INDEX)))
        self.itemSelectionChanged.connect(self.selectionChangedSig.emit)

    # ------------------------------------------------------------------ #
    def dragEnterEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.source() is self:
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.source() is self:
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    # ------------------------------------------------------------------ #
    def _apply_icon_size(self) -> None:
        w = self._thumb_px
        h = int(w * 1.35)
        self.setIconSize(QSize(w, h))
        self.setGridSize(QSize(w + 26, h + 34))

    def set_thumb_size(self, px: int) -> None:
        self._thumb_px = max(80, min(360, px))
        self._loader.target_px = self._thumb_px
        self._apply_icon_size()
        if self._model is not None:
            self.reload()

    def set_model(self, model: Optional[PdfDocumentModel]) -> None:
        self._loader.stop()
        self._model = model
        self.reload()

    # ------------------------------------------------------------------ #
    def reload(self) -> None:
        self._loader.stop()
        self.clear()
        if self._model is None or not self._model.unlocked:
            return
        w, h = self._thumb_px, int(self._thumb_px * 1.35)
        placeholder = QIcon(_placeholder(w, h))
        for i in range(self._model.page_count):
            item = QListWidgetItem(placeholder, str(i + 1))
            item.setData(_STORED_INDEX, i)
            item.setData(_RENDERED, False)
            item.setTextAlignment(Qt.AlignHCenter | Qt.AlignBottom)
            self.addItem(item)
        self._loader.start(self._model)

    def _item_by_stored(self, index: int) -> Optional[QListWidgetItem]:
        for row in range(self.count()):
            item = self.item(row)
            if item.data(_STORED_INDEX) == index:
                return item
        return None

    def _on_thumb(self, index: int, pixmap: QPixmap) -> None:
        item = self._item_by_stored(index)
        if item is not None:
            item.setIcon(QIcon(pixmap))
            item.setData(_RENDERED, True)

    # ------------------------------------------------------------------ #
    # Explicit drag-and-drop reordering
    # ------------------------------------------------------------------ #
    def dropEvent(self, event) -> None:  # noqa: N802 (Qt override)
        if event.source() is not self:
            event.ignore()
            return
        selected_rows = sorted(self.row(i) for i in self.selectedItems())
        if not selected_rows:
            event.ignore()
            return

        drop_row = self._drop_row(event)
        current = list(range(self.count()))
        moving = list(selected_rows)
        remaining = [r for r in current if r not in moving]

        # Count how many moving rows sit before the drop point to adjust target.
        insert_at = drop_row - sum(1 for r in moving if r < drop_row)
        insert_at = max(0, min(insert_at, len(remaining)))

        new_row_order = remaining[:insert_at] + moving + remaining[insert_at:]
        if new_row_order == current:
            event.ignore()
            return
        event.acceptProposedAction()
        self._reorder_rows(new_row_order, keep_selection=moving)

    def _drop_row(self, event) -> int:
        pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
        item = self.itemAt(pos)
        if item is None:
            return self.count()
        row = self.row(item)
        rect = self.visualItemRect(item)
        # Drop after the item if the cursor is past its horizontal midpoint.
        if pos.x() > rect.center().x():
            row += 1
        return row

    def _reorder_rows(self, new_row_order: List[int], keep_selection: List[int]) -> None:
        """Apply a new *visual row* order and push it to the document."""
        if self._model is None:
            return
        stored = [self.item(r).data(_STORED_INDEX) for r in new_row_order]
        keep_stored = {self.item(r).data(_STORED_INDEX) for r in keep_selection}
        try:
            self._model.reorder(stored)
        except Exception:
            self.reload()
            return
        # Rebuild items to match the new order (simplest + reliable).
        self.reload()
        # Restore selection to the moved pages at their new positions.
        self.clearSelection()
        for i, s in enumerate(stored):
            if s in keep_stored:
                self.item(i).setSelected(True)
        self.orderChanged.emit()

    # ------------------------------------------------------------------ #
    # Button-driven moves (for single or multi selection)
    # ------------------------------------------------------------------ #
    def move_selected(self, direction: int) -> None:
        """Move the selected pages left (-1) or right (+1) by one slot."""
        if self._model is None:
            return
        rows = sorted(self.row(i) for i in self.selectedItems())
        if not rows:
            return
        count = self.count()
        if direction < 0 and rows[0] <= 0:
            return
        if direction > 0 and rows[-1] >= count - 1:
            return

        moving = set(rows)
        rest = [r for r in range(count) if r not in moving]
        # Insertion position within ``rest`` (which excludes the moving block).
        pos = rows[0] + (1 if direction > 0 else -1)
        pos = max(0, min(pos, len(rest)))
        new_row_order = rest[:pos] + rows + rest[pos:]
        if new_row_order == list(range(count)):
            return
        self._reorder_rows(new_row_order, keep_selection=rows)

    # ------------------------------------------------------------------ #
    def selected_indices(self) -> List[int]:
        return sorted(item.data(_STORED_INDEX) for item in self.selectedItems())

    def re_render(self, indices: List[int]) -> None:
        """Force re-rendering of the given page indices (e.g. after rotation)."""
        if self._model is None:
            return
        for i in indices:
            item = self._item_by_stored(i)
            if item is not None:
                item.setData(_RENDERED, False)
        self._loader.start(self._model, list(indices))
