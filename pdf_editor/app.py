"""Application bootstrap: creates the QApplication, applies theming and shows
the first main window."""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication

from pdf_editor import __app_name__


def _apply_dark_palette(app: QApplication) -> None:
    """A modern flat dark theme that works across platforms."""
    app.setStyle("Fusion")
    palette = QPalette()
    base = QColor(32, 33, 36)
    panel = QColor(43, 45, 49)
    text = QColor(226, 227, 229)
    accent = QColor(66, 133, 244)

    palette.setColor(QPalette.Window, panel)
    palette.setColor(QPalette.WindowText, text)
    palette.setColor(QPalette.Base, base)
    palette.setColor(QPalette.AlternateBase, panel)
    palette.setColor(QPalette.ToolTipBase, panel)
    palette.setColor(QPalette.ToolTipText, text)
    palette.setColor(QPalette.Text, text)
    palette.setColor(QPalette.Button, panel)
    palette.setColor(QPalette.ButtonText, text)
    palette.setColor(QPalette.BrightText, QColor(255, 90, 90))
    palette.setColor(QPalette.Link, accent)
    palette.setColor(QPalette.Highlight, accent)
    palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(120, 120, 120))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(120, 120, 120))
    app.setPalette(palette)

    app.setStyleSheet(
        """
        QToolTip { color: #e2e3e5; background-color: #2b2d31; border: 1px solid #3c3f45; }
        QPushButton {
            background-color: #3a3d42; border: 1px solid #4a4d52; border-radius: 6px;
            padding: 5px 12px;
        }
        QPushButton:hover { background-color: #45484e; }
        QPushButton:pressed { background-color: #2f3237; }
        QPushButton:disabled { color: #6b6e72; background-color: #34363a; }
        QPushButton#accent { background-color: #4285f4; border: none; color: white; font-weight: 600; }
        QPushButton#accent:hover { background-color: #5591f5; }
        QPushButton#danger { background-color: #b23b3b; border: none; color: white; }
        QPushButton#danger:hover { background-color: #c94b4b; }
        QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {
            background-color: #202124; border: 1px solid #4a4d52; border-radius: 6px; padding: 4px 6px;
        }
        QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border: 1px solid #4285f4; }
        QListWidget { background-color: #202124; border: 1px solid #3c3f45; border-radius: 8px; }
        QTabWidget::pane { border: 1px solid #3c3f45; border-radius: 6px; }
        QTabBar::tab {
            background: #34363a; padding: 7px 14px; border-top-left-radius: 6px;
            border-top-right-radius: 6px; margin-right: 2px;
        }
        QTabBar::tab:selected { background: #4285f4; color: white; }
        QProgressBar { border: 1px solid #4a4d52; border-radius: 6px; text-align: center; background: #202124; }
        QProgressBar::chunk { background-color: #4285f4; border-radius: 5px; }
        QGroupBox { border: 1px solid #3c3f45; border-radius: 8px; margin-top: 10px; padding-top: 8px; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #9aa0a6; }
        """
    )


def main() -> int:
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setOrganizationName("PixelPDF")
    _apply_dark_palette(app)

    # Imported here to keep worker-process imports light.
    from pdf_editor.main_window import MainWindow

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
