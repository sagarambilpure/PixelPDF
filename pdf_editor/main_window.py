"""Main application window: tabbed sessions, menus, toolbar and drag-and-drop."""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog, QMainWindow, QMessageBox, QStyle, QTabWidget, QToolBar,
    QToolButton, QWidget,
)

from pdf_editor import __app_name__, __version__
from pdf_editor.widgets.session_widget import SessionWidget


class MainWindow(QMainWindow):
    # Keep references to extra windows so they are not garbage-collected.
    _windows: List["MainWindow"] = []

    def __init__(self):
        super().__init__()
        MainWindow._windows.append(self)
        self.setWindowTitle(__app_name__)
        self.resize(1360, 860)
        self.setAcceptDrops(True)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.currentChanged.connect(lambda _: self._on_tab_changed())
        self.setCentralWidget(self.tabs)

        new_btn = QToolButton()
        new_btn.setText("  +  ")
        new_btn.setToolTip("New session (Ctrl+T)")
        new_btn.clicked.connect(self.new_session)
        self.tabs.setCornerWidget(new_btn, Qt.TopRightCorner)

        self._build_actions()
        self._build_menus()
        self.statusBar().showMessage("Ready")

        self.new_session()

    # ================================================================== #
    # Actions
    # ================================================================== #
    def _icon(self, standard) -> QIcon:
        return self.style().standardIcon(standard)

    def _build_actions(self) -> None:
        s = self.style()
        self.act_new_session = QAction("New Session", self, shortcut="Ctrl+T",
                                       triggered=self.new_session)
        self.act_new_window = QAction("New Window", self, shortcut="Ctrl+N",
                                      triggered=self.new_window)
        self.act_open = QAction(self._icon(QStyle.SP_DialogOpenButton), "Open PDF\u2026",
                                self, shortcut=QKeySequence.Open, triggered=self._open)
        self.act_save = QAction(self._icon(QStyle.SP_DialogSaveButton), "Save",
                                self, shortcut=QKeySequence.Save, triggered=self._save)
        self.act_save_as = QAction("Save As\u2026", self, shortcut="Ctrl+Shift+S",
                                   triggered=self._save_as)
        self.act_save_protected = QAction("Save As Protected\u2026", self,
                                          triggered=self._save_protected)
        self.act_close_tab = QAction("Close Session", self, shortcut="Ctrl+W",
                                     triggered=lambda: self._close_tab(self.tabs.currentIndex()))
        self.act_exit = QAction("Exit", self, shortcut="Ctrl+Q", triggered=self.close)

        self.act_undo = QAction("Undo", self, shortcut=QKeySequence.Undo,
                                triggered=lambda: self._dispatch("undo"))
        self.act_redo = QAction("Redo", self, shortcut=QKeySequence.Redo,
                                triggered=lambda: self._dispatch("redo"))
        self.act_revert = QAction("Revert to Original", self,
                                  triggered=lambda: self._dispatch("revert_original"))

        self.act_rotate_left = QAction("Rotate Left", self, shortcut="Ctrl+L",
                                       triggered=lambda: self._dispatch("rotate_selected", -90))
        self.act_rotate_right = QAction("Rotate Right", self, shortcut="Ctrl+R",
                                        triggered=lambda: self._dispatch("rotate_selected", 90))
        self.act_rotate_all = QAction("Rotate All Right", self,
                                      triggered=lambda: self._dispatch("rotate_all", 90))
        self.act_delete = QAction("Delete Pages", self, shortcut=QKeySequence.Delete,
                                  triggered=lambda: self._dispatch("delete_selected"))
        self.act_duplicate = QAction("Duplicate Pages", self,
                                     triggered=lambda: self._dispatch("duplicate_selected"))
        self.act_blank = QAction("Insert Blank Page", self,
                                 triggered=lambda: self._dispatch("insert_blank"))
        self.act_extract = QAction("Extract Pages\u2026", self,
                                   triggered=lambda: self._dispatch("extract_selected"))
        self.act_export_img = QAction("Export Page as Image\u2026", self,
                                      triggered=lambda: self._dispatch("export_page_image"))
        self.act_watermark = QAction("Add Watermark\u2026", self,
                                     triggered=lambda: self._dispatch("add_watermark"))
        self.act_crop = QAction("Crop Page\u2026", self, shortcut="Ctrl+Shift+C",
                                triggered=lambda: self._dispatch("crop_current"))
        self.act_move_left = QAction("Move Page Left", self, shortcut="Ctrl+Left",
                                     triggered=lambda: self._dispatch("move_pages", -1))
        self.act_move_right = QAction("Move Page Right", self, shortcut="Ctrl+Right",
                                      triggered=lambda: self._dispatch("move_pages", 1))
        self.act_revert_page = QAction("Revert Page to Original", self,
                                       triggered=lambda: self._dispatch("revert_current_page"))

        self.act_sign_image = QAction("Image on Page\u2026", self,
                                      triggered=lambda: self._dispatch("add_image_on_page"))
        self.act_sign_text = QAction("Text\u2026", self,
                                     triggered=lambda: self._dispatch("add_text_signature"))
        self.act_edit_text = QAction("Edit Text\u2026", self,
                                     triggered=lambda: self._dispatch("edit_text"))
        self.act_shape = QAction("Shape (rect / ellipse / line)\u2026", self,
                                 triggered=lambda: self._dispatch("add_shape"))
        self.act_draw = QAction("Draw (pens / highlighter / eraser)\u2026", self,
                                triggered=lambda: self._dispatch("draw_on_page"))
        self.act_image_page = QAction("Insert Image as Page\u2026", self,
                                      triggered=lambda: self._dispatch("insert_image_page"))
        self.act_images_pdf = QAction("Images \u2192 New PDF\u2026", self,
                                      triggered=lambda: self._dispatch("images_to_new_pdf"))

        self.act_merge = QAction("Merge PDFs (all / selected)", self,
                                 triggered=lambda: self._dispatch("merge_documents"))
        self.act_split = QAction("Split PDF\u2026", self,
                                 triggered=lambda: self._dispatch("split_current"))
        self.act_compress = QAction("Compress PDF\u2026", self,
                                    triggered=lambda: self._dispatch("compress_current"))
        self.act_recover = QAction("Password Recovery\u2026", self,
                                   triggered=lambda: self._dispatch("recover_current"))
        self.act_home = QAction("Action Menu", self, shortcut="Ctrl+H",
                                triggered=lambda: self._dispatch("show_launcher"))
        self.act_about = QAction("About", self, triggered=self._about)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        m_file = bar.addMenu("&File")
        m_file.addAction(self.act_new_session)
        m_file.addAction(self.act_new_window)
        m_file.addSeparator()
        m_file.addAction(self.act_open)
        m_file.addSeparator()
        m_file.addAction(self.act_save)
        m_file.addAction(self.act_save_as)
        m_file.addAction(self.act_save_protected)
        m_file.addSeparator()
        m_file.addAction(self.act_close_tab)
        m_file.addAction(self.act_exit)

        m_edit = bar.addMenu("&Edit")
        m_edit.addAction(self.act_undo)
        m_edit.addAction(self.act_redo)
        m_edit.addSeparator()
        m_edit.addAction(self.act_revert)

        m_page = bar.addMenu("&Page")
        m_page.addAction(self.act_rotate_left)
        m_page.addAction(self.act_rotate_right)
        m_page.addAction(self.act_rotate_all)
        m_page.addSeparator()
        m_page.addAction(self.act_move_left)
        m_page.addAction(self.act_move_right)
        m_page.addSeparator()
        m_page.addAction(self.act_crop)
        m_page.addAction(self.act_delete)
        m_page.addAction(self.act_duplicate)
        m_page.addAction(self.act_blank)
        m_page.addSeparator()
        m_page.addAction(self.act_extract)
        m_page.addAction(self.act_export_img)
        m_page.addAction(self.act_watermark)
        m_page.addAction(self.act_revert_page)

        m_insert = bar.addMenu("&Insert")
        m_insert.addAction(self.act_sign_text)
        m_insert.addAction(self.act_edit_text)
        m_insert.addAction(self.act_sign_image)
        m_insert.addAction(self.act_shape)
        m_insert.addAction(self.act_draw)
        m_insert.addSeparator()
        m_insert.addAction(self.act_image_page)
        m_insert.addAction(self.act_blank)

        m_tools = bar.addMenu("&Tools")
        m_tools.addAction(self.act_merge)
        m_tools.addAction(self.act_split)
        m_tools.addAction(self.act_compress)
        m_tools.addSeparator()
        m_sec = m_tools.addMenu("Security")
        m_sec.addAction(self.act_recover)
        m_sec.addAction(self.act_save_protected)

        m_view = bar.addMenu("&View")
        m_view.addAction(self.act_home)

        m_help = bar.addMenu("&Help")
        m_help.addAction(self.act_about)

    # ================================================================== #
    # Sessions / tabs
    # ================================================================== #
    def current_session(self) -> Optional[SessionWidget]:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, SessionWidget) else None

    def new_session(self) -> SessionWidget:
        session = SessionWidget()
        session.statusMessage.connect(self.statusBar().showMessage)
        session.titleChanged.connect(self._sync_title)
        session.undoStateChanged.connect(self._on_undo_state)
        index = self.tabs.addTab(session, session.title())
        self.tabs.setCurrentIndex(index)
        self._on_undo_state(False, False, False)
        return session

    def _on_undo_state(self, can_undo: bool, can_redo: bool, can_revert: bool) -> None:
        self.act_undo.setEnabled(can_undo)
        self.act_redo.setEnabled(can_redo)
        self.act_revert.setEnabled(can_revert)

    def _on_tab_changed(self) -> None:
        self._sync_title()
        session = self.current_session()
        if session is not None:
            session._update_undo_actions()
        else:
            self._on_undo_state(False, False, False)

    def new_window(self) -> None:
        window = MainWindow()
        window.show()

    def _dispatch(self, method: str, *args) -> None:
        session = self.current_session()
        if session is None:
            session = self.new_session()
        getattr(session, method)(*args)

    def _open(self) -> None:
        session = self.current_session() or self.new_session()
        session.add_pdfs()

    def _save(self) -> None:
        self._dispatch("save")

    def _save_as(self) -> None:
        self._dispatch("save_as", False)

    def _save_protected(self) -> None:
        self._dispatch("save_as", True)

    def _close_tab(self, index: int) -> None:
        widget = self.tabs.widget(index)
        if not isinstance(widget, SessionWidget):
            return
        if widget.has_unsaved():
            reply = QMessageBox.question(
                self, "Unsaved changes",
                f"{widget.session.title} has unsaved changes. Close it anyway?")
            if reply != QMessageBox.Yes:
                return
        widget.cleanup()
        self.tabs.removeTab(index)
        widget.deleteLater()
        if self.tabs.count() == 0:
            self.new_session()

    def _sync_title(self) -> None:
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, SessionWidget):
                self.tabs.setTabText(i, widget.title())
        session = self.current_session()
        base = __app_name__
        if session is not None:
            self.setWindowTitle(f"{session.title()} \u2014 {base}")
        else:
            self.setWindowTitle(base)

    # ================================================================== #
    # Drag & drop
    # ================================================================== #
    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            if any(u.toLocalFile().lower().endswith(".pdf") for u in event.mimeData().urls()):
                event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        paths = [u.toLocalFile() for u in event.mimeData().urls()
                 if u.toLocalFile().lower().endswith(".pdf")]
        if not paths:
            return
        session = self.current_session() or self.new_session()
        session.open_files(paths)

    # ================================================================== #
    def _about(self) -> None:
        QMessageBox.about(
            self, f"About {__app_name__}",
            f"<h3>{__app_name__} {__version__}</h3>"
            "<p>A local, cross-platform PDF editor.</p>"
            "<p>Edit, reorder, merge, split, watermark, encrypt and unlock PDFs "
            "\u2014 everything runs on your machine, nothing is uploaded.</p>"
            "<p style='color:#9aa0a6'>Built with PySide6, PyMuPDF and pikepdf.</p>")

    def closeEvent(self, event) -> None:  # noqa: N802
        unsaved = any(
            isinstance(self.tabs.widget(i), SessionWidget) and self.tabs.widget(i).has_unsaved()
            for i in range(self.tabs.count()))
        if unsaved:
            reply = QMessageBox.question(
                self, "Unsaved changes",
                "Some sessions have unsaved changes. Exit anyway?")
            if reply != QMessageBox.Yes:
                event.ignore()
                return
        for i in range(self.tabs.count()):
            widget = self.tabs.widget(i)
            if isinstance(widget, SessionWidget):
                widget.cleanup()
        if self in MainWindow._windows:
            MainWindow._windows.remove(self)
        super().closeEvent(event)
