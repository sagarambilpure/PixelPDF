"""A single editing *session*: a PDF list, a page grid and a preview, plus all
page/document operations exposed as methods (called by in-panel buttons and by
the main-window menu/toolbar)."""
from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton,
    QSlider, QSplitter, QStackedWidget, QToolBar, QToolButton, QVBoxLayout,
    QWidget,
)

from pdf_editor.core import security
from pdf_editor.core.pdf_model import PdfDocumentModel
from pdf_editor.core.session import Session
from pdf_editor.dialogs.bruteforce_dialog import BruteForceDialog
from pdf_editor.dialogs.compress_dialog import CompressDialog
from pdf_editor.dialogs.crop_dialog import CropDialog
from pdf_editor.dialogs.draw_dialog import DrawDialog
from pdf_editor.dialogs.encrypt_dialog import EncryptDialog
from pdf_editor.dialogs.password_dialog import PasswordDialog
from pdf_editor.dialogs.placement_dialog import PlacementDialog
from pdf_editor.dialogs.split_dialog import SplitDialog
from pdf_editor.dialogs.watermark_dialog import WatermarkDialog
from pdf_editor.core import rendering
from pdf_editor.widgets.page_grid_widget import PageGridWidget
from pdf_editor.widgets.pdf_list_widget import PdfListWidget
from pdf_editor.widgets.preview_widget import PreviewWidget
from pdf_editor.widgets.welcome_widget import WelcomeWidget

_IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.gif *.tiff *.webp);;All files (*.*)"


def _tool_button(text: str, tooltip: str, slot) -> QPushButton:
    btn = QPushButton(text)
    btn.setToolTip(tooltip)
    btn.clicked.connect(slot)
    return btn


def _make_toolbar() -> QToolBar:
    """A horizontal toolbar that collapses overflow into a '\u00bb' popup rather
    than clipping buttons when the window is narrow."""
    tb = QToolBar()
    tb.setMovable(False)
    tb.setFloatable(False)
    tb.setIconSize(tb.iconSize())
    tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    tb.setStyleSheet(
        "QToolBar { border:none; spacing:4px; }"
        "QToolButton { background-color:#3a3d42; border:1px solid #4a4d52;"
        " border-radius:6px; padding:5px 10px; }"
        "QToolButton:hover { background-color:#45484e; }"
        "QToolButton:pressed { background-color:#2f3237; }"
        "QToolButton:disabled { color:#6b6e72; background-color:#34363a; }")
    return tb


def _tb_action(toolbar: QToolBar, text: str, tooltip: str, slot):
    """Add a text action to a toolbar and return it (participates in overflow)."""
    act = toolbar.addAction(text, slot)
    act.setToolTip(tooltip)
    return act


class SessionWidget(QWidget):
    statusMessage = Signal(str)
    titleChanged = Signal()
    undoStateChanged = Signal(bool, bool, bool)  # can_undo, can_redo, can_revert

    def __init__(self, parent=None):
        super().__init__(parent)
        self.session = Session()
        self._current: Optional[PdfDocumentModel] = None

        splitter = QSplitter(Qt.Horizontal)

        # ---- Left: PDF list ------------------------------------------------
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(6, 6, 6, 6)
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>PDFs</b>"))
        header.addStretch(1)
        left_layout.addLayout(header)
        left_btns = QHBoxLayout()
        left_btns.addWidget(_tool_button("+ Add", "Add PDF files to this session", self.add_pdfs))
        self.merge_btn = _tool_button("Merge all", "Merge all PDFs (in list order) into one", self.merge_documents)
        left_btns.addWidget(self.merge_btn)
        left_layout.addLayout(left_btns)
        self.pdf_list = PdfListWidget(self.session)
        self.pdf_list.pdfSelected.connect(self._on_pdf_selected)
        self.pdf_list.unlockRequested.connect(self.unlock_document)
        self.pdf_list.removeRequested.connect(self._remove_document)
        left_layout.addWidget(self.pdf_list)
        hint = QLabel("Drag to reorder \u2022 order defines merge sequence")
        hint.setStyleSheet("color:#6b6e72; font-size:11px;")
        hint.setWordWrap(True)
        left_layout.addWidget(hint)

        # ---- Center: page grid + toolbar ----------------------------------
        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(6, 6, 6, 6)

        # Row 1: page operations (arrange / rotate / crop / delete ...).
        page_tools = _make_toolbar()
        self.move_left_act = _tb_action(page_tools, "\u25C0", "Move selected page(s) left", lambda: self.move_pages(-1))
        self.move_right_act = _tb_action(page_tools, "\u25B6", "Move selected page(s) right", lambda: self.move_pages(1))
        _tb_action(page_tools, "\u27f2", "Rotate left 90\u00b0", lambda: self.rotate_selected(-90))
        _tb_action(page_tools, "\u27f3", "Rotate right 90\u00b0", lambda: self.rotate_selected(90))
        _tb_action(page_tools, "\u2702\uFE0F Crop", "Crop the current page", self.crop_current)
        _tb_action(page_tools, "\U0001F5D1\uFE0F Delete", "Delete selected pages", self.delete_selected)
        _tb_action(page_tools, "\u29C9 Duplicate", "Duplicate selected pages", self.duplicate_selected)
        _tb_action(page_tools, "\u2795 Blank", "Insert a blank page after selection", self.insert_blank)
        _tb_action(page_tools, "\u2702\uFE0F Extract", "Extract selected pages to a new PDF", self.extract_selected)
        self.revert_page_act = _tb_action(page_tools, "\u21A9\uFE0F Revert page", "Restore this page to its original", self.revert_current_page)

        tb_row = QHBoxLayout()
        tb_row.setContentsMargins(0, 0, 0, 0)
        tb_row.addWidget(page_tools, 1)
        tb_row.addWidget(QLabel("Size"))
        size_slider = QSlider(Qt.Horizontal)
        size_slider.setRange(90, 300)
        size_slider.setValue(150)
        size_slider.setFixedWidth(110)
        size_slider.valueChanged.connect(self._on_thumb_size)
        tb_row.addWidget(size_slider)
        center_layout.addLayout(tb_row)

        # Row 2: content tools (text / image / shape / draw / objects ...).
        content_tools = _make_toolbar()
        _tb_action(content_tools, "\U0001F5DB\uFE0F Text", "Add or edit text on the page", self.text_tool)
        _tb_action(content_tools, "\U0001F5BC\uFE0F Image", "Place an image/signature on the page", self.add_image_on_page)
        _tb_action(content_tools, "\u25A2 Shape", "Draw a rectangle, ellipse or line", self.add_shape)
        _tb_action(content_tools, "\u270F\uFE0F Draw", "Freehand draw with pens / highlighter / eraser", self.draw_on_page)
        _tb_action(content_tools, "\U0001F5C2\uFE0F Objects", "Move, restyle, replace or delete objects on this page", self.edit_objects)
        _tb_action(content_tools, "\U0001F4C4 Image Page", "Insert image(s) as new page(s)", self.insert_image_page)
        center_layout.addWidget(content_tools)

        self.grid = PageGridWidget()
        self.grid.selectionChangedSig.connect(self._on_grid_selection)
        self.grid.pageActivated.connect(self._on_page_activated)
        self.grid.orderChanged.connect(lambda: self._mark_dirty())
        center_layout.addWidget(self.grid)
        self.grid_status = QLabel("No PDF selected")
        self.grid_status.setStyleSheet("color:#9aa0a6; font-size:11px;")
        center_layout.addWidget(self.grid_status)

        # ---- Right: preview ------------------------------------------------
        self.preview = PreviewWidget()

        splitter.addWidget(left)
        splitter.addWidget(center)
        splitter.addWidget(self.preview)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 1)
        # Keep panels from collapsing to nothing while dragging the splitter.
        left.setMinimumWidth(180)
        center.setMinimumWidth(260)
        self.preview.setMinimumWidth(280)
        splitter.setChildrenCollapsible(False)
        splitter.setSizes([260, 560, 520])
        self._splitter = splitter

        # ---- Editor page (toolbar strip + splitter) -----------------------
        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(0)

        # Single top row: navigation, history and document-level tools.
        strip = QHBoxLayout()
        strip.setContentsMargins(8, 6, 8, 6)
        home_btn = _tool_button("\u2039 Home", "Back to the action menu (your session stays open)", self.show_launcher)
        strip.addWidget(home_btn)
        add_btn = _tool_button("\u2795 Add PDF", "Add more PDFs to edit / merge", self.add_pdfs)
        add_btn.setObjectName("accent")
        strip.addWidget(add_btn)
        nav_tb = _make_toolbar()
        self.undo_act = _tb_action(nav_tb, "\u21B6 Undo", "Undo last change (Ctrl+Z)", self.undo)
        self.redo_act = _tb_action(nav_tb, "\u21B7 Redo", "Redo (Ctrl+Y)", self.redo)
        self.revert_act = _tb_action(nav_tb, "\u21BA Revert PDF", "Discard all changes to this PDF", self.revert_original)
        self.undo_act.setEnabled(False)
        self.redo_act.setEnabled(False)
        self.revert_act.setEnabled(False)
        nav_tb.addSeparator()
        _tb_action(nav_tb, "\U0001F517 Merge", "Merge all PDFs in this session", self.merge_documents)
        _tb_action(nav_tb, "\u2702\uFE0F Split", "Split the current PDF", self.split_current)
        _tb_action(nav_tb, "\U0001F5DC\uFE0F Compress", "Reduce the PDF file size", self.compress_current)
        _tb_action(nav_tb, "\U0001F4A7 Watermark", "Add a watermark", self.add_watermark)
        strip.addWidget(nav_tb, 1)
        save_btn = _tool_button("\U0001F4BE Save As", "Save your edits to a NEW PDF (your original is never changed)", self.save)
        save_btn.setObjectName("accent")
        strip.addWidget(save_btn)
        strip.addWidget(_tool_button("\U0001F512 Protect & Save", "Encrypt and save to a new password-protected PDF", lambda: self.save_as(True)))
        editor_layout.addLayout(strip)
        editor_layout.addWidget(splitter)

        # Keep the undo/redo/revert buttons in sync with the current doc state.
        self.undoStateChanged.connect(self._sync_undo_buttons)

        # ---- Welcome launcher ---------------------------------------------
        self.welcome = WelcomeWidget()
        self.welcome.actionTriggered.connect(self._on_launcher_action)
        self.welcome.resumeRequested.connect(self._resume_session)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.welcome)   # index 0
        self.stack.addWidget(editor)         # index 1

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.stack)

        self._update_actions_enabled()
        self._update_view()
        self._update_page_buttons()

    # ================================================================== #
    # View switching (launcher <-> editor)
    # ================================================================== #
    def _update_view(self) -> None:
        self.stack.setCurrentIndex(1 if self.session.documents else 0)

    def show_launcher(self) -> None:
        self.stack.setCurrentIndex(0)
        self.welcome.set_has_session(bool(self.session.documents))

    def _resume_session(self) -> None:
        if self.session.documents:
            self.stack.setCurrentIndex(1)

    def _on_launcher_action(self, key: str) -> None:
        if key == "edit":
            self._start_editing()
        elif key == "recover":
            self._launch_recover()

    def _start_editing(self) -> None:
        """Ask how to start (open PDF / blank / from images), then set it up."""
        # If the session already has documents, just jump straight into editing.
        if self.session.documents:
            self._resume_session()
            return
        from pdf_editor.dialogs.start_dialog import StartDialog
        dialog = StartDialog(self)
        if not dialog.exec() or dialog.choice is None:
            return
        if dialog.choice == StartDialog.OPEN_PDF:
            self.add_pdfs()
        elif dialog.choice == StartDialog.BLANK:
            self._start_blank()

    def _start_blank(self) -> None:
        model = PdfDocumentModel(name="Untitled.pdf")
        model.insert_blank_page(0)
        model.modified = False
        self.session.add_model(model)
        self.pdf_list.rebuild(select_uid=model.uid)
        self.titleChanged.emit()
        self._update_view()
        self.statusMessage.emit("Started a new blank PDF.")

    def _launch_recover(self) -> None:
        before = {d.uid for d in self.session.documents}
        # Recovery works directly on a file; don't auto-prompt for a password.
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Choose a locked PDF to recover", "",
            "PDF files (*.pdf);;All files (*.*)")
        if not paths:
            return
        for path in paths:
            try:
                self.session.add_document(path)
            except Exception as exc:
                QMessageBox.warning(self, "Open failed", f"Could not open\n{path}\n\n{exc}")
        self.pdf_list.rebuild()
        self._update_view()
        target = None
        for model in self.session.documents:
            if model.uid not in before:
                target = model
        if target is None:
            target = self._current
        if target is None:
            return
        self._current = target
        if target.unlocked:
            QMessageBox.information(
                self, "Unlock by Brute Force",
                f"{target.name} is not locked \u2014 nothing to recover.")
            return
        self._recover_password(target)

    # ================================================================== #
    # Session / document plumbing
    # ================================================================== #
    def title(self) -> str:
        star = "*" if self.has_unsaved() else ""
        return f"{self.session.title}{star}"

    def has_unsaved(self) -> bool:
        return any(d.modified for d in self.session.documents)

    def open_files(self, paths) -> None:
        added = None
        locked_new = []
        for path in paths:
            if not path.lower().endswith(".pdf"):
                continue
            try:
                added = self.session.add_document(path)
                if not added.unlocked:
                    locked_new.append(added)
            except Exception as exc:
                QMessageBox.warning(self, "Open failed", f"Could not open\n{path}\n\n{exc}")
        self.pdf_list.rebuild(select_uid=added.uid if added else None)
        if added is not None:
            self.statusMessage.emit(f"Opened {os.path.basename(added.path)}")
        self.titleChanged.emit()
        self._update_view()
        # Prompt for the password inline for any locked PDF just added, so the
        # user can start editing straight away. Brute force stays separate.
        for model in locked_new:
            self._prompt_password(model)

    def add_pdfs(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Open PDF files", "", "PDF files (*.pdf);;All files (*.*)")
        if paths:
            self.open_files(paths)

    def current_document(self) -> Optional[PdfDocumentModel]:
        return self._current

    def _on_pdf_selected(self, model: PdfDocumentModel) -> None:
        # If this is just a refresh of the already-selected PDF (e.g. triggered
        # by rebuilding the list after an edit), keep the current page grid and
        # preview intact instead of resetting back to page 1.
        same = (model is self._current and self.grid._model is model)
        self._current = model
        if same:
            self._update_status()
            self._update_actions_enabled()
            self._update_undo_actions()
            self._update_page_buttons()
            return
        if model.unlocked:
            self.grid.set_model(model)
            self.preview.show_page(model, 0 if model.page_count else -1)
        else:
            self.grid.set_model(None)
            self.preview.clear()
        self._update_status()
        self._update_actions_enabled()
        self._update_undo_actions()
        self._update_page_buttons()

    def _remove_document(self, model: PdfDocumentModel) -> None:
        was_current = model is self._current
        self.session.remove_document(model)
        if was_current:
            self._current = None
            self.grid.set_model(None)
            self.preview.clear()
        self.pdf_list.rebuild()
        # Re-sync current from list selection.
        self._current = self.pdf_list.current_model()
        if self._current is not None:
            self._on_pdf_selected(self._current)
        self.titleChanged.emit()
        self._update_actions_enabled()
        self._update_view()

    # ================================================================== #
    # Unlocking
    # ================================================================== #
    def unlock_document(self, model: PdfDocumentModel) -> None:
        error = ""
        while True:
            dialog = PasswordDialog(model.name, self, error=error)
            if not dialog.exec():
                return
            if dialog.recover_requested:
                self._recover_password(model)
                return
            if model.authenticate(dialog.password()):
                self._after_unlock(model)
                return
            error = "Incorrect password. Try again or use recovery."

    def _prompt_password(self, model: PdfDocumentModel) -> None:
        """Ask for the password of a just-added locked PDF so editing can begin."""
        self.unlock_document(model)

    def _recover_password(self, model: PdfDocumentModel) -> None:
        if not model.path:
            QMessageBox.information(self, "Recovery", "This document has no source file to recover from.")
            return
        dialog = BruteForceDialog(model.path, model.name, self)
        if dialog.exec() and dialog.found_password is not None:
            self._handle_found_password(model, dialog.found_password)

    def _handle_found_password(self, model: PdfDocumentModel, password: str) -> None:
        """Reveal the found password and let the user unlock or save a copy \u2014
        without ever modifying the original file on disk."""
        from pdf_editor.dialogs.recovery_result_dialog import RecoveryResultDialog
        result = RecoveryResultDialog(model.name, password, self)
        result.exec()
        if result.result_action == RecoveryResultDialog.UNLOCK:
            if model.authenticate(password):
                self._after_unlock(model)
        elif result.result_action == RecoveryResultDialog.SAVE_COPY:
            self._save_unlocked_copy(model, password)
        else:
            self.statusMessage.emit(f"Password for {model.name}: {password}")

    def _save_unlocked_copy(self, model: PdfDocumentModel, password: str) -> None:
        import os
        import fitz
        suggested = os.path.splitext(model.name)[0] + "_unlocked.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save unlocked copy as", suggested, "PDF files (*.pdf)")
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        if model.path and os.path.abspath(path) == os.path.abspath(model.path):
            QMessageBox.warning(
                self, "Choose a different file",
                "To keep your original safe, please save the unlocked copy under "
                "a different name.")
            return
        try:
            src = fitz.open(model.path)
            src.authenticate(password)
            src.save(path, encryption=fitz.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
            src.close()
            self.statusMessage.emit(f"Saved unlocked copy: {os.path.basename(path)}")
            QMessageBox.information(
                self, "Saved",
                f"An unlocked copy was saved to:\n{path}\n\nThe original file is unchanged.")
        except Exception as exc:
            QMessageBox.warning(self, "Save failed", str(exc))

    def _after_unlock(self, model: PdfDocumentModel) -> None:
        self.pdf_list.rebuild(select_uid=model.uid)
        self._current = model
        self.grid.set_model(model)
        self.preview.show_page(model, 0 if model.page_count else -1)
        self.statusMessage.emit(f"Unlocked {model.name}")
        self._update_status()
        self._update_actions_enabled()
        self._update_undo_actions()

    def recover_current(self) -> None:
        model = self._current
        if model is None:
            self.statusMessage.emit("Open a PDF first.")
            return
        if model.unlocked:
            QMessageBox.information(self, "Password Recovery",
                                    f"{model.name} is not locked \u2014 nothing to recover.")
            return
        self._recover_password(model)

    # ================================================================== #
    # Page operations
    # ================================================================== #
    def _require_pages(self, need_selection: bool = True):
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Select an unlocked PDF first.")
            return None, None
        indices = self.grid.selected_indices()
        if need_selection and not indices:
            self.statusMessage.emit("Select one or more pages first.")
            return None, None
        return model, indices

    def _mark_dirty(self) -> None:
        if self._current is not None:
            self._current.modified = True
        self.pdf_list.rebuild(select_uid=self._current.uid if self._current else None)
        self.titleChanged.emit()
        self._update_status()
        self._update_undo_actions()

    # ================================================================== #
    # Undo / redo / revert (per current PDF)
    # ================================================================== #
    def _update_undo_actions(self) -> None:
        model = self._current
        can_undo = bool(model and model.unlocked and model.can_undo)
        can_redo = bool(model and model.unlocked and model.can_redo)
        can_revert = bool(model and model.unlocked and model._original_bytes is not None)
        self.undoStateChanged.emit(can_undo, can_redo, can_revert)

    def _sync_undo_buttons(self, can_undo: bool, can_redo: bool, can_revert: bool) -> None:
        self.undo_act.setEnabled(can_undo)
        self.redo_act.setEnabled(can_redo)
        self.revert_act.setEnabled(can_revert)

    def _reload_after_state_change(self) -> None:
        """Refresh grid/preview/list after undo/redo/revert replaced the doc."""
        model = self._current
        if model is None:
            return
        sel = self.grid.selected_indices()
        keep = sel[0] if sel else 0
        self.grid.set_model(model)
        if model.page_count:
            keep = min(keep, model.page_count - 1)
            self.preview.show_page(model, keep)
        else:
            self.preview.clear()
        self.pdf_list.rebuild(select_uid=model.uid)
        self.titleChanged.emit()
        self._update_status()
        self._update_undo_actions()

    def undo(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        if model.undo():
            self._reload_after_state_change()
            self.statusMessage.emit("Undo")
        else:
            self.statusMessage.emit("Nothing to undo")

    def redo(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        if model.redo():
            self._reload_after_state_change()
            self.statusMessage.emit("Redo")
        else:
            self.statusMessage.emit("Nothing to redo")

    def revert_original(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        if QMessageBox.question(
            self, "Revert to original",
            f"Discard all changes to {model.name} and restore the original?",
        ) != QMessageBox.Yes:
            return
        if model.revert_to_original():
            self._reload_after_state_change()
            self.statusMessage.emit(f"Reverted {model.name} to original")
        else:
            self.statusMessage.emit("No original state stored for this PDF.")

    def rotate_selected(self, delta: int) -> None:
        model, indices = self._require_pages()
        if model is None:
            return
        model.rotate_pages(indices, delta)
        self.grid.re_render(indices)
        self._refresh_preview_if_visible(indices)
        self._mark_dirty()

    def rotate_all(self, delta: int) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        model.rotate_all(delta)
        self.grid.re_render(list(range(model.page_count)))
        self._mark_dirty()

    def delete_selected(self) -> None:
        model, indices = self._require_pages()
        if model is None:
            return
        if len(indices) >= model.page_count:
            QMessageBox.information(self, "Delete", "You cannot delete every page.")
            return
        if QMessageBox.question(
            self, "Delete pages",
            f"Delete {len(indices)} page(s)? This affects the in-memory copy until you save.",
        ) != QMessageBox.Yes:
            return
        model.delete_pages(indices)
        self.grid.reload()
        self.preview.show_page(model, 0 if model.page_count else -1)
        self._mark_dirty()

    def duplicate_selected(self) -> None:
        model, indices = self._require_pages()
        if model is None:
            return
        model.duplicate_pages(indices)
        self.grid.reload()
        self._mark_dirty()

    def insert_blank(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Select an unlocked PDF first.")
            return
        indices = self.grid.selected_indices()
        at = (indices[-1] + 1) if indices else model.page_count
        model.insert_blank_page(at)
        self.grid.reload()
        self._mark_dirty()

    def extract_selected(self) -> None:
        model, indices = self._require_pages()
        if model is None:
            return
        extracted = model.extract_to_doc(indices)
        new_model = PdfDocumentModel(doc=extracted, name=f"Extract_{model.name}")
        self.session.add_model(new_model)
        self.pdf_list.rebuild(select_uid=new_model.uid)
        self.statusMessage.emit(f"Extracted {len(indices)} page(s) into a new PDF.")
        self.titleChanged.emit()

    def export_page_image(self) -> None:
        model, indices = self._require_pages()
        if model is None:
            return
        index = indices[0]
        path, _ = QFileDialog.getSaveFileName(
            self, "Export page as image", f"page_{index + 1}.png",
            "PNG image (*.png);;JPEG image (*.jpg)")
        if not path:
            return
        try:
            model.export_page_image(index, path)
            self.statusMessage.emit(f"Saved image: {os.path.basename(path)}")
        except Exception as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def add_watermark(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Select an unlocked PDF first.")
            return
        selected = self.grid.selected_indices()
        dialog = WatermarkDialog(has_selection=bool(selected), parent=self)
        if not dialog.exec():
            return
        cfg = dialog.config()
        indices = selected if cfg["scope"] == "selected" else list(range(model.page_count))
        model.add_text_watermark(
            indices, cfg["text"], fontsize=cfg["fontsize"], color=cfg["color"],
            opacity=cfg["opacity"], angle=cfg["angle"])
        self.grid.re_render(indices)
        self._refresh_preview_if_visible(indices)
        self._mark_dirty()

    # ================================================================== #
    # Images, signatures, crop
    # ================================================================== #
    def _active_page_index(self) -> int:
        selected = self.grid.selected_indices()
        return selected[0] if selected else 0

    def _render_editor_pixmap(self, model: PdfDocumentModel, index: int,
                              target_px: int = 850):
        page = model.page(index)
        zoom = rendering.zoom_for_width(page, target_px)
        return rendering.render_pixmap(page, zoom), zoom

    def add_image_on_page(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        if model.page_count == 0:
            return
        image_path, _ = QFileDialog.getOpenFileName(
            self, "Choose an image to place on the page "
                  "(PNG with transparency works best for signatures)",
            "", _IMAGE_FILTER)
        if not image_path:
            return
        index = self._active_page_index()
        pixmap, scale = self._render_editor_pixmap(model, index)
        dialog = PlacementDialog(pixmap, scale, mode="image",
                                 image_path=image_path, parent=self)
        if not dialog.exec() or dialog.result_rect is None:
            return
        r = dialog.result_rect
        import fitz
        model.add_image_overlay(
            index, image_path,
            fitz.Rect(r.x(), r.y(), r.x() + r.width(), r.y() + r.height()),
            keep_proportion=dialog.result_keep_proportion,
            opacity=dialog.result_opacity)
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Image added on page.")

    # Backwards-compatible alias.
    add_signature_image = add_image_on_page

    def text_tool(self) -> None:
        """Unified text tool: edit existing text on the page, or add new."""
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        items = model.list_text_annots(index)
        if items:
            from pdf_editor.dialogs.text_manager_dialog import TextManagerDialog
            dialog = TextManagerDialog(items, self, allow_add=True)
            if not dialog.exec():
                return
            if dialog.result_action == "add":
                self._add_new_text(model, index)
                return
            item = dialog.selected_item
            if item is None:
                return
            if dialog.result_action == "delete":
                model.delete_text_annot(index, item["xref"])
            elif dialog.result_action == "update":
                model.update_text_annot(
                    index, item["xref"], dialog.new_text, dialog.new_fontsize,
                    dialog.new_color, dialog.new_font)
            else:
                return
            self.grid.re_render([index])
            self._refresh_preview_if_visible([index])
            self._mark_dirty()
            self.statusMessage.emit("Text updated.")
        else:
            self._add_new_text(model, index)

    def _add_new_text(self, model, index: int) -> None:
        pixmap, scale = self._render_editor_pixmap(model, index)
        dialog = PlacementDialog(pixmap, scale, mode="text", parent=self)
        if not dialog.exec() or dialog.result_rect is None:
            return
        r = dialog.result_rect
        import fitz
        model.add_text_annot(
            index, fitz.Rect(r.x(), r.y(), r.x() + r.width(), r.y() + r.height()),
            dialog.result_text, fontsize=dialog.result_fontsize,
            color=dialog.result_color, font=dialog.result_font)
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Text added \u2014 click Text again to edit it.")

    def draw_on_page(self) -> None:
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        pixmap, scale = self._render_editor_pixmap(model, index)
        existing = model.get_ink_strokes(index)
        dialog = DrawDialog(pixmap, scale, parent=self, existing_strokes=existing)
        if not dialog.exec():
            return
        # The editor returns the full set of strokes (old + new, minus erased),
        # so replace all freehand ink on the page with the result.
        model.set_ink_strokes(index, dialog.result_strokes)
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Drawing updated.")

    def edit_objects(self) -> None:
        """Open the objects manager to move / restyle / replace / delete objects."""
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        if not model.list_page_objects(index):
            QMessageBox.information(
                self, "Edit objects",
                f"No editable objects found on page {index + 1}.\n\n"
                "Add text, shapes, drawings or images first, then manage them here.")
            return
        from pdf_editor.dialogs.objects_dialog import ObjectsDialog
        dialog = ObjectsDialog(model, index, parent=self)
        dialog.exec()
        # The dialog edits the model live and rolls back itself on cancel, so we
        # just refresh the views to match the final state.
        self.grid.re_render([index])
        self.preview.show_page(model, index)
        if dialog.committed:
            self._mark_dirty()
            self.statusMessage.emit("Objects updated.")
        else:
            self._update_undo_actions()

    def move_pages(self, direction: int) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        self.grid.move_selected(direction)
        self._mark_dirty()

    def revert_current_page(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            return
        index = self._active_page_index()
        if not model.can_revert_page(index):
            self.statusMessage.emit("This page has no original to revert to (it was added).")
            return
        if model.revert_page(index):
            self.grid.re_render([index])
            self._refresh_preview_if_visible([index])
            self._mark_dirty()
            self.statusMessage.emit(f"Reverted page {index + 1} to original.")

    def compress_current(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        try:
            original_size = len(model.to_bytes())
        except Exception:
            original_size = 0
        dialog = CompressDialog(model, original_size, self)
        if not dialog.exec() or dialog.result_bytes is None:
            return
        import fitz
        doc = fitz.open("pdf", dialog.result_bytes)
        base = os.path.splitext(model.name)[0]
        new_model = PdfDocumentModel(doc=doc, name=f"{base}_compressed.pdf")
        self.session.add_model(new_model)
        self.pdf_list.rebuild(select_uid=new_model.uid)
        self.titleChanged.emit()
        self._update_view()
        self.statusMessage.emit(
            f"Compressed copy added ({len(dialog.result_bytes) // 1024} KB).")

    def add_text_signature(self) -> None:
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        pixmap, scale = self._render_editor_pixmap(model, index)
        dialog = PlacementDialog(pixmap, scale, mode="text", parent=self)
        if not dialog.exec() or dialog.result_rect is None:
            return
        r = dialog.result_rect
        import fitz
        model.add_text_annot(
            index, fitz.Rect(r.x(), r.y(), r.x() + r.width(), r.y() + r.height()),
            dialog.result_text, fontsize=dialog.result_fontsize,
            color=dialog.result_color, font=dialog.result_font)
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Text added (double-click a page or use Insert \u2192 Edit Text to change it).")

    def edit_text(self) -> None:
        """Edit or delete text previously added to the current page."""
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        items = model.list_text_annots(index)
        if not items:
            QMessageBox.information(
                self, "Edit Text",
                f"No editable text found on page {index + 1}.\n\n"
                "Add text first with the Text tool, then you can re-edit it here.")
            return
        from pdf_editor.dialogs.text_manager_dialog import TextManagerDialog
        dialog = TextManagerDialog(items, self)
        if not dialog.exec():
            return
        action = dialog.result_action
        item = dialog.selected_item
        if item is None:
            return
        if action == "delete":
            model.delete_text_annot(index, item["xref"])
        elif action == "update":
            model.update_text_annot(
                index, item["xref"], dialog.new_text, dialog.new_fontsize,
                dialog.new_color, dialog.new_font)
        else:
            return
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Text updated.")

    def add_shape(self) -> None:
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        pixmap, scale = self._render_editor_pixmap(model, index)
        dialog = PlacementDialog(pixmap, scale, mode="shape", parent=self)
        if not dialog.exec() or dialog.result_rect is None:
            return
        r = dialog.result_rect
        import fitz
        model.add_shape(
            index, dialog.result_shape_type,
            fitz.Rect(r.x(), r.y(), r.x() + r.width(), r.y() + r.height()),
            color=dialog.result_shape_color, fill=dialog.result_shape_fill,
            width=dialog.result_shape_width)
        self.grid.re_render([index])
        self._refresh_preview_if_visible([index])
        self._mark_dirty()
        self.statusMessage.emit("Shape added.")

    def crop_current(self) -> None:
        model = self._current
        if model is None or not model.unlocked or model.page_count == 0:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        index = self._active_page_index()
        pixmap, scale = self._render_editor_pixmap(model, index)
        dialog = CropDialog(pixmap, scale, parent=self)
        if not dialog.exec() or dialog.result_rect is None:
            return
        r = dialog.result_rect
        import fitz
        rect = fitz.Rect(r.x(), r.y(), r.x() + r.width(), r.y() + r.height())
        try:
            if dialog.apply_all:
                model.crop_all_pages(rect)
                targets = list(range(model.page_count))
            else:
                model.crop_page(index, rect)
                targets = [index]
        except Exception as exc:
            QMessageBox.warning(self, "Crop failed", str(exc))
            return
        self.grid.re_render(list(targets))
        self._refresh_preview_if_visible(list(targets))
        self._mark_dirty()
        self.statusMessage.emit("Cropped.")

    def insert_image_page(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Open and unlock a PDF first.")
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Choose image(s) to add as page(s)", "", _IMAGE_FILTER)
        if not paths:
            return
        selected = self.grid.selected_indices()
        at = (selected[-1] + 1) if selected else model.page_count
        try:
            for offset, path in enumerate(paths):
                model.insert_image_as_page(path, at=at + offset, snapshot=(offset == 0))
        except Exception as exc:
            QMessageBox.warning(self, "Insert failed", str(exc))
            return
        self.grid.reload()
        self._mark_dirty()
        self.statusMessage.emit(f"Added {len(paths)} image page(s).")

    def images_to_new_pdf(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Choose images to convert into a PDF", "", _IMAGE_FILTER)
        if not paths:
            return
        try:
            model = self.session.images_to_pdf(paths)
        except Exception as exc:
            QMessageBox.warning(self, "Conversion failed", str(exc))
            return
        self.pdf_list.rebuild(select_uid=model.uid)
        self.titleChanged.emit()
        self.statusMessage.emit(f"Created a PDF from {len(paths)} image(s).")
        self._update_view()

    # ================================================================== #
    # Document-level operations
    # ================================================================== #
    def merge_documents(self) -> None:
        if len(self.session.documents) < 2:
            QMessageBox.information(self, "Merge", "Add at least two PDFs to merge.")
            return
        # Merge the selected PDFs if 2+ are highlighted, else merge all.
        selected = self.pdf_list.selected_models()
        subset = selected if len(selected) >= 2 else None
        try:
            merged = self.session.merge(models=subset)
        except PermissionError as exc:
            QMessageBox.warning(self, "Merge blocked", str(exc))
            return
        self.session.add_model(merged)
        self.pdf_list.rebuild(select_uid=merged.uid)
        n = len(subset) if subset else len(self.session.documents) - 1
        self.statusMessage.emit(f"Merged {n} PDFs into a new document.")
        self.titleChanged.emit()
        self._update_view()

    def split_current(self) -> None:
        model = self._current
        if model is None or not model.unlocked:
            self.statusMessage.emit("Select an unlocked PDF first.")
            return
        dialog = SplitDialog(model.page_count, self)
        if not dialog.exec():
            return
        cfg = dialog.config()
        try:
            written = self.session.split_ranges(
                model, cfg["out_dir"], mode=cfg["mode"], size=cfg["size"],
                ranges=cfg["ranges"])
            QMessageBox.information(
                self, "Split complete", f"Wrote {len(written)} file(s) to:\n{cfg['out_dir']}")
        except Exception as exc:
            QMessageBox.warning(self, "Split failed", str(exc))

    def save(self) -> None:
        # We never overwrite the user's original files \u2014 saving always writes
        # to a new file the user chooses.
        self.save_as(encrypt=False)

    def _protected_source_paths(self) -> set:
        """Absolute paths of every original file opened in this session \u2014 these
        must never be overwritten."""
        paths = set()
        for doc in self.session.documents:
            if doc.source_path:
                paths.add(os.path.abspath(doc.source_path))
        return paths

    def save_as(self, encrypt: bool = False) -> None:
        model = self._current
        if model is None:
            return
        if not model.unlocked:
            self.statusMessage.emit("Unlock the PDF before saving.")
            return
        base = os.path.splitext(model.name)[0]
        # Suggest a new name so the original is never overwritten by default.
        suggested = base + "_edited.pdf"
        while True:
            path, _ = QFileDialog.getSaveFileName(
                self, "Save PDF as (a new file)", suggested, "PDF files (*.pdf)")
            if not path:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            if os.path.abspath(path) in self._protected_source_paths():
                QMessageBox.warning(
                    self, "Choose a different file",
                    "To keep your original files safe, PixelPDF never overwrites "
                    "a file you opened. Please pick a new name/location.")
                suggested = base + "_edited.pdf"
                continue
            break
        try:
            if encrypt:
                dialog = EncryptDialog(self)
                if not dialog.exec():
                    return
                cfg = dialog.config()
                security.save_encrypted(
                    model.to_bytes(), path,
                    user_password=cfg["user_password"],
                    owner_password=cfg["owner_password"],
                    allow_printing=cfg["allow_printing"],
                    allow_copy=cfg["allow_copy"],
                    allow_modify=cfg["allow_modify"])
                model.modified = False
                model.path = path
                model.name = os.path.basename(path)
            else:
                model.save_plain(path)
            self._after_save(model)
        except Exception as exc:
            QMessageBox.warning(self, "Save failed", str(exc))

    def _after_save(self, model: PdfDocumentModel) -> None:
        self.pdf_list.rebuild(select_uid=model.uid)
        self.statusMessage.emit(f"Saved {model.name}")
        self.titleChanged.emit()
        self._update_status()

    # ================================================================== #
    # Preview / selection helpers
    # ================================================================== #
    def _on_grid_selection(self) -> None:
        indices = self.grid.selected_indices()
        if indices and self._current is not None:
            self.preview.show_page(self._current, indices[0])
        self._update_status()
        self._update_page_buttons()

    def _update_page_buttons(self) -> None:
        model = self._current
        indices = self.grid.selected_indices()
        has_sel = bool(indices) and model is not None and model.unlocked
        count = model.page_count if (model and model.unlocked) else 0
        self.move_left_act.setEnabled(has_sel and indices[0] > 0)
        self.move_right_act.setEnabled(has_sel and indices[-1] < count - 1)
        can_revert = (has_sel and len(indices) == 1
                      and model.can_revert_page(indices[0]))
        self.revert_page_act.setEnabled(bool(can_revert))

    def _on_page_activated(self, index: int) -> None:
        if self._current is not None:
            self.preview.show_page(self._current, index)

    def _refresh_preview_if_visible(self, indices) -> None:
        if self._current is None:
            return
        shown = self.grid.selected_indices()
        if shown and shown[0] in indices:
            self.preview.show_page(self._current, shown[0])

    def _on_thumb_size(self, value: int) -> None:
        self.grid.set_thumb_size(value)

    def _update_status(self) -> None:
        model = self._current
        if model is None:
            self.grid_status.setText("No PDF selected")
            return
        if not model.unlocked:
            self.grid_status.setText(f"{model.name} \u2014 locked")
            return
        sel = len(self.grid.selected_indices())
        self.grid_status.setText(
            f"{model.name} \u2014 {model.page_count} pages"
            + (f", {sel} selected" if sel else ""))

    def _update_actions_enabled(self) -> None:
        self.merge_btn.setEnabled(len(self.session.documents) >= 2)

    # ================================================================== #
    def cleanup(self) -> None:
        self.grid._loader.stop()
        self.session.close()
