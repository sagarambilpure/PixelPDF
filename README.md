# PixelPDF — Local PDF Editor

<p align="center">
  <b>A fully local, cross-platform PDF editor. Nothing is uploaded — every operation runs on your machine.</b>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img alt="Qt" src="https://img.shields.io/badge/UI-PySide6%20(Qt)-41cd52">
  <img alt="Platforms" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-green">
</p>

Built with **PySide6** (Qt), **PyMuPDF** and **pikepdf**.

<!-- Add a screenshot or GIF here once you have one:
<p align="center"><img src="docs/screenshots/editor.png" width="820"></p>
-->

---

## ✨ Features

**Pages**
- Reorder by drag-and-drop or ◀ ▶ buttons (thumbnail grid)
- Rotate (left / right / all), crop interactively, delete, duplicate, insert blank
- Extract selected pages into a new PDF, export a page as PNG/JPEG
- Revert a single page to its original

**Content editing**
- Add and **re-edit** text (font, size, color)
- Place images / signatures, draw shapes (rect / ellipse / line)
- Freehand **draw** with pens, highlighter and eraser (existing strokes stay editable)
- **Objects manager**: select any object (from the list *or* by clicking it in the preview), move, restyle, replace or delete — with live preview and undo

**Documents**
- Open and work on many PDFs at once (multi-select)
- Reorder PDFs — the order defines the **merge** sequence
- **Merge**, **split** (per page / every N / ranges), **compress** (with live preview + presets), watermark

**Security**
- Open password-protected PDFs (inline unlock)
- **Save protected** — AES-256 encryption with permissions
- **Password recovery** (multi-threaded brute force) for a PDF you own but forgot the password to:
  - Numeric, alphanumeric, custom character set, mask (prefix/suffix), or wordlist
  - Length ranges (e.g. 1 → 10), uses all CPU cores, **live per-thread view** and ETA
  - Shows the recovered password and lets you save an unlocked copy — **never overwrites your original**

**Workflow & safety**
- Friendly action launcher, **multiple sessions** (tabs) and **windows**
- Drag-and-drop PDFs anywhere; dark, easy-to-use UI
- **Undo / redo / revert**; your original files are never overwritten (save always writes a new file)

---

## 🚀 Download & run (no Python needed)

Grab a prebuilt app from the [**Releases**](../../releases) page:

| OS | Download | Run |
|----|----------|-----|
| **Windows** | `PixelPDF-Windows.zip` | Unzip, open the `PixelPDF` folder, double-click **`PixelPDF.exe`** |
| **macOS** | `PixelPDF-macOS.zip` | Unzip, double-click **`PixelPDF.app`** (first run: right-click → Open) |
| **Linux** | `PixelPDF-Linux.tar.gz` | Extract, run `./PixelPDF` inside the folder |

> These are self-contained — nothing else needs to be installed on the target machine.
> Unsigned apps may trigger a SmartScreen (Windows) or Gatekeeper (macOS) prompt on first launch; choose *Run anyway* / right-click → *Open*.

---

## 🛠️ Run from source

```bash
# 1. Create an environment (Python 3.10+)
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run
python run.py
```

> **Windows + Anaconda note:** the Anaconda *base* environment ships an older
> Visual C++ runtime that is incompatible with Qt 6. If you see
> `ImportError: DLL load failed while importing QtWidgets`, use a fresh conda
> env instead:
> ```bash
> conda create -y -n pdfeditor python=3.12
> conda activate pdfeditor
> pip install -r requirements.txt
> python run.py
> ```

Convenience launchers are included: `run.bat`, `run.ps1`.

---

## 📦 Build a standalone app yourself

Each OS is built on its own machine (executables can't be cross-compiled).
The scripts install everything into an isolated build environment and produce
the app.

```bash
# Windows
build_windows.bat            # -> dist\PixelPDF\PixelPDF.exe

# macOS
chmod +x build_macos.sh && ./build_macos.sh   # -> dist/PixelPDF.app

# Linux
chmod +x build_linux.sh && ./build_linux.sh   # -> dist/PixelPDF/PixelPDF
```

All three use the shared [`PixelPDF.spec`](PixelPDF.spec).

### Automated builds (GitHub Actions)

Pushing a tag like `v1.0.0` triggers [the release workflow](.github/workflows/build.yml),
which builds Windows, macOS and Linux apps on their native runners and attaches
them to a GitHub Release automatically.

```bash
git tag v1.0.0
git push origin v1.0.0
```

---

## ✅ Tests

```bash
python tests/smoke_test.py                       # core engine + headless UI
python tests/cancel_test.py                      # password-recovery cancellation
python tests/real_pdf_test.py "/path/to/pdfs"    # end-to-end on real files
```

---

## 🗂️ Project layout

```
run.py                       Entry point (handles multiprocessing freeze)
PixelPDF.spec                PyInstaller build recipe (all OSes)
build_windows.bat / *.sh     One-command build scripts
pdf_editor/
  app.py                     QApplication + dark theme
  main_window.py             Tabs, menus, drag-and-drop, windows
  core/                      pdf_model, session, security, rendering, password_recovery
  workers/                   thumbnail loader, brute-force controller (QThread + processes)
  dialogs/                   password, brute-force, encrypt, watermark, split,
                             compress, crop, draw, objects, placement, start, ...
  widgets/                   welcome launcher, pdf list, page grid, preview, session
tests/                       smoke_test, cancel_test, real_pdf_test
```

---

## 🔒 A note on password recovery

The recovery tool is for unlocking PDFs **you own** or are authorised to access
when the password has been forgotten. Recovery time grows very quickly with
password length and character-set size; long, complex passwords may be
infeasible to recover.

## 📄 License

[MIT](LICENSE) — do whatever you like; no warranty.
