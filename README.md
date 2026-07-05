# PixelPDF — Local PDF Editor

<p align="center">
  <b>A fully local, cross-platform PDF editor. Nothing is uploaded — every operation runs on your machine.</b>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img alt="Qt" src="https://img.shields.io/badge/UI-PySide6%20(Qt)-41cd52">
  <img alt="Engine" src="https://img.shields.io/badge/engine-PyMuPDF%20%2B%20pikepdf-orange">
  <img alt="Platforms" src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey">
  <img alt="Privacy" src="https://img.shields.io/badge/privacy-100%25%20offline-success">
</p>

PixelPDF is a complete desktop PDF workshop built with **PySide6** (Qt), **PyMuPDF** and **pikepdf**. Edit pages and content, merge and split, compress, watermark, encrypt with AES‑256, and even brute‑force recover a password for a PDF you own — all offline, with your **original files never overwritten**.

<!-- Add a screenshot or GIF here once you have one:
<p align="center"><img src="docs/screenshots/editor.png" width="820"></p>
-->

---

## ✨ Why PixelPDF

- 🔒 **100% offline & private** — no accounts, no cloud, no telemetry. Your documents never leave your computer.
- 🧰 **A full toolbox, not a viewer** — real page + content editing, document assembly, security and recovery in one app.
- ♻️ **Non‑destructive by design** — every save writes a *new* file; undo/redo and per‑page revert keep you safe.
- 🖥️ **Cross‑platform** — native prebuilt apps for Windows, macOS and Linux (no Python required).
- 🗂️ **Multi‑document workflow** — tabbed sessions and multiple windows for working on many PDFs at once.

---

## 🚀 Feature overview

<table>
<tr>
<td width="33%" valign="top">

**📄 Pages**
- Reorder (drag / buttons)
- Rotate & crop
- Delete / duplicate
- Insert blank page
- Extract to new PDF
- Export page as image
- Revert a single page

</td>
<td width="33%" valign="top">

**✏️ Content**
- Add & re‑edit text
- Place images / signatures
- Draw shapes
- Freehand pen & highlighter
- Text watermarks
- Unified objects manager

</td>
<td width="33%" valign="top">

**🗃️ Documents & security**
- Merge multiple PDFs
- Split (page / N / ranges)
- Compress with presets
- AES‑256 encryption
- Open locked PDFs
- Password recovery

</td>
</tr>
</table>

---

## 📄 Page tools

- **Reorder** pages by drag‑and‑drop in the thumbnail grid, or nudge with the ◀ ▶ buttons (`Ctrl+←` / `Ctrl+→`).
- **Rotate** left, right, or the whole document 90° at a time (`Ctrl+L` / `Ctrl+R`).
- **Interactive crop** — drag a rectangle over the page, move it, resize from the corner handle, then apply to one page or all pages (`Ctrl+Shift+C`). Rotation‑aware coordinate handling keeps crops accurate.
- **Delete**, **duplicate**, and **insert blank** (A4 portrait) pages — all multi‑select aware.
- **Extract** any selection of pages into a brand‑new PDF within the session.
- **Export a page as an image** — PNG or JPEG at a configurable DPI (default 200).
- **Revert a single page** back to how it looked when the PDF was opened, without touching the rest of the document.
- **Adjustable thumbnail size** (90–300 px) with a slider; thumbnails render asynchronously so the grid stays responsive.

## ✏️ Content editing

- **Text** — add text anywhere with an interactive placement editor, then **re‑edit or delete it later** from a dedicated text manager. Choose font (Helvetica, Times, Courier + bold variants), size (6–200 pt) and color. Stored as FreeText annotations so styling survives round‑trips.
- **Images & signatures** — place PNG/JPG/BMP/GIF/TIFF/WebP with drag‑to‑position, corner‑resize (aspect‑locked) and opacity control.
- **Shapes** — rectangle, ellipse and line with stroke color/width, optional fill, and opacity. Saved as native, re‑editable PDF annotations.
- **Freehand drawing** — pen, semi‑transparent highlighter, and eraser. Six preset colors plus a custom picker, width slider (1–30 px), undo‑stroke and clear‑all. The eraser removes *any* stroke, including ones added earlier.
- **Watermarks** — repeating text watermark with configurable text, size (8–300 pt), angle (±180°, default 45°), opacity (5–100%) and color, applied to selected pages or the whole document.
- **Images → pages / PDF** — insert one or more images as new pages, or convert a batch of images into a fresh PDF.
- **Objects manager** — select *any* object (from the list **or** by clicking it directly in the preview) to move, recolor, replace an image, or delete it — with live preview and in‑dialog undo.

## 🗃️ Document assembly

- **Merge** all PDFs in a session — or just a highlighted subset — into one document. The order in the PDF list defines the merge sequence (drag to rearrange).
- **Split** with three modes: one file per page, every N pages, or explicit custom ranges (e.g. `1-3, 4, 5-10`). Outputs are auto‑numbered into a folder you choose.
- **Compress** with five quality presets (Maximum → Smallest) or a fine‑grained 5–100% slider, complete with a **live per‑page preview** and estimated file size before you commit. The result is added as a new document.
- **Work on many PDFs at once** — each is loaded fully into memory so originals are never locked and every copy edits independently.

## 🔒 Security & password recovery

- **Open password‑protected PDFs** — inline unlock with user *or* owner password, and a show‑password toggle.
- **Save protected** — encrypt on save with **AES‑256**, separate user/owner passwords, and granular permissions (printing, copying, modifying/annotating).
- **Password recovery** for a PDF you own but can't remember the password to:
  - **Attack modes** — numeric PIN, alphanumeric, custom character set, **mask** (prefix + charset + suffix), or **wordlist/dictionary** file.
  - **Charset builder** — digits, lower/upper case, symbols, space and custom extras, with a configurable length range (1–64).
  - **Fast & parallel** — a multi‑process pool uses all CPU cores, tries common weak passwords first, and shows a **live per‑thread view** of attempts plus a candidate‑space estimate.
  - **Safe results** — copy the recovered password, unlock it right in the editor, or save an unlocked copy to a new file. **Your original is never modified.**

## 🧭 Workflow & UI

- **Tabbed sessions** (`Ctrl+T`) and **multiple windows** (`Ctrl+N`), each with its own PDF list, selections and undo history.
- **Friendly action launcher** / welcome screen to open a PDF, start blank, build from images, or jump straight into password recovery.
- **Drag‑and‑drop** PDFs onto the window to open them.
- **Undo / redo** (`Ctrl+Z` / `Ctrl+Y`, up to 40 snapshots), plus **revert whole document** or a single page.
- **Three‑pane layout** — PDF list (with lock indicators and inline unlock), page grid, and a zoomable preview (fit / zoom in / zoom out).
- **Dark, responsive UI** with an auto‑collapsing toolbar and a status bar for live feedback.

### ⌨️ Keyboard shortcuts

| Shortcut | Action | Shortcut | Action |
|----------|--------|----------|--------|
| `Ctrl+T` | New session | `Ctrl+Z` | Undo |
| `Ctrl+N` | New window | `Ctrl+Y` | Redo |
| `Ctrl+O` | Open PDF | `Ctrl+L` | Rotate left |
| `Ctrl+S` | Save (new file) | `Ctrl+R` | Rotate right |
| `Ctrl+Shift+S` | Save As | `Ctrl+←` / `Ctrl+→` | Move page left / right |
| `Ctrl+W` | Close tab | `Ctrl+Shift+C` | Crop page |
| `Ctrl+H` | Action menu (home) | `Delete` | Delete selected pages |
| `Ctrl+Q` | Exit | | |

> Every "Save" writes a **new** file — PixelPDF never overwrites your original.

---

## 📥 Download & run (no Python needed)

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

## 🧱 Tech stack

| Layer | Library | Role |
|-------|---------|------|
| UI | **PySide6 (Qt 6)** | Windows, dialogs, dark theme, drag‑and‑drop |
| PDF engine | **PyMuPDF (fitz)** | Rendering, page ops, annotations, compression |
| Encryption | **pikepdf** | AES‑256 encryption & permissions on save |
| Packaging | **PyInstaller** | Self‑contained apps for each OS |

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
