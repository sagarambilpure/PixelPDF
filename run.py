"""Entry point for PixelPDF - a local, cross-platform PDF editor.

Run with:  python run.py
"""
import multiprocessing


def _main() -> None:
    # Imported lazily so that worker processes spawned for password recovery
    # do not pull in the (heavy) Qt stack when they re-import this module.
    from pdf_editor.app import main
    main()


if __name__ == "__main__":
    # Required for PyInstaller / Windows "spawn" multiprocessing.
    multiprocessing.freeze_support()
    _main()
