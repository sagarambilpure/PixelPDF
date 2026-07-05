# Contributing to PixelPDF

Thanks for your interest! PixelPDF is a local, cross-platform PDF editor built
with PySide6, PyMuPDF and pikepdf.

## Getting set up

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

If you're on Windows with Anaconda and hit a Qt DLL error, use a fresh conda env
(see the README's "Run from source" note).

## Before opening a pull request

1. **Run the tests** — they're fast and run headless:

   ```bash
   python tests/smoke_test.py
   python tests/cancel_test.py
   ```

2. **Keep it local-first.** PixelPDF never uploads or phones home. Please don't
   add network calls or telemetry.

3. **Match the style.** The code favors small, focused modules:
   - `core/` — pure PDF logic (no Qt where practical)
   - `workers/` — background threads / processes
   - `dialogs/`, `widgets/` — the Qt UI
   - Password-recovery worker functions stay free of Qt imports so worker
     processes stay lightweight.

4. **Don't overwrite user files.** Saving must always write to a new file.

## Reporting bugs / requesting features

Open an issue using the templates in `.github/ISSUE_TEMPLATE`. Include your OS,
how you ran the app (source or a prebuilt release), and steps to reproduce.

## Building the standalone apps

Each OS builds on its own machine via `build_windows.bat` / `build_macos.sh` /
`build_linux.sh` (all use `PixelPDF.spec`). Tagging `vX.Y.Z` triggers the CI to
build and publish all three automatically.

By contributing you agree your contributions are licensed under the project's
[MIT License](LICENSE).
