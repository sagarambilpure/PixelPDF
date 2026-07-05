"""Allow ``python -m pdf_editor`` to launch the app."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from pdf_editor.app import main
    main()
