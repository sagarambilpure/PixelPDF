# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for PixelPDF.

Builds a single self-contained application (no Python needed on the target
machine). Run PyInstaller with this spec on each OS to get that platform's
build:

    pyinstaller PixelPDF.spec

Outputs:
  * Windows / Linux -> dist/PixelPDF/PixelPDF(.exe)   (one-folder, fast start)
  * macOS           -> dist/PixelPDF.app              (double-clickable bundle)

We rely on PyInstaller's built-in PySide6 hook (it pulls in only the Qt
libraries actually imported), and just make sure the PDF libraries and their
data are collected.
"""
import sys
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = []
binaries = []
hiddenimports = ["fitz", "pymupdf", "pikepdf", "PIL", "PIL.Image"]

# PyMuPDF and pikepdf ship compiled extensions + data; collect them fully.
for pkg in ("fitz", "pymupdf", "pikepdf"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

# Our own package (so lazily-imported dialogs are all included).
hiddenimports += collect_submodules("pdf_editor")

block_cipher = None

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Qt modules we never use - keeps the bundle much smaller.
    excludes=[
        "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick",
        "PySide6.QtQuick3D", "PySide6.Qt3DCore", "PySide6.Qt3DRender",
        "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel", "PySide6.QtWebSockets",
        "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets", "PySide6.QtBluetooth", "PySide6.QtNfc",
        "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors",
        "PySide6.QtSerialPort", "PySide6.QtSql", "PySide6.QtTest",
        "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools",
        "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.Qt3DAnimation",
        "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtStateMachine",
        "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSpatialAudio",
        "PySide6.QtHttpServer", "PySide6.QtGraphs", "PySide6.QtQuickWidgets",
        "tkinter", "matplotlib", "numpy", "pytest", "IPython", "notebook",
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PixelPDF",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,           # GUI app: no console window
    disable_windowed_traceback=False,
    argv_emulation=(sys.platform == "darwin"),
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="PixelPDF",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="PixelPDF.app",
        icon=None,
        bundle_identifier="com.pixelpdf.editor",
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": "1.0.0",
        },
    )
