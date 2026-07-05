"""Generate a screenshot of PixelPDF for the README, headlessly.

Renders the main window (with a sample PDF loaded) to a PNG using Qt's offscreen
platform + QWidget.grab(), so no real display is needed.

Run:  QT_QPA_PLATFORM=offscreen python docs/make_screenshot.py
"""
from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fitz  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402


def _make_sample(path: str) -> None:
    doc = fitz.open()
    for i in range(4):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 90), f"Sample document", fontsize=22)
        page.insert_text((72, 130), f"Page {i + 1} of 4", fontsize=14, color=(0.4, 0.4, 0.4))
        page.draw_rect(fitz.Rect(72, 160, 523, 460), color=(0.26, 0.52, 0.96), width=1.5)
        page.insert_text((90, 200), "PixelPDF — a fully local PDF editor.", fontsize=13)
    doc.save(path)
    doc.close()


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    from pdf_editor.app import _apply_dark_palette
    from pdf_editor.main_window import MainWindow

    _apply_dark_palette(app)
    win = MainWindow()
    win.resize(1280, 800)

    tmp = tempfile.mkdtemp()
    sample = os.path.join(tmp, "sample.pdf")
    _make_sample(sample)
    session = win.current_session()
    session.open_files([sample])
    app.processEvents()
    # Let the incremental thumbnail loader render a few frames.
    for _ in range(200):
        app.processEvents()

    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "screenshots")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "editor.png")
    win.grab().save(out)
    print(f"Saved screenshot: {out}")


if __name__ == "__main__":
    main()
