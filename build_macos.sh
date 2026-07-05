#!/usr/bin/env bash
# =====================================================================
#  Build a standalone PixelPDF app for macOS.
#  Produces:  dist/PixelPDF.app   (double-clickable; share this .app)
#
#  Run this ON A MAC (you cannot build a mac app from Windows/Linux).
#
#  Prerequisites to BUILD (not to run the finished app):
#    * Python 3.10+ (python.org or Homebrew)
#    * The app's packages + PyInstaller (this script installs them)
# =====================================================================
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
echo "Using Python: $($PY --version)"

# Isolated build environment so we don't touch the user's system Python.
if [ ! -d ".build-venv" ]; then
  "$PY" -m venv .build-venv
fi
# shellcheck disable=SC1091
source .build-venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

python -m PyInstaller --noconfirm --clean PixelPDF.spec

echo
echo "============================================================"
echo " Done.  Your app is:  dist/PixelPDF.app"
echo " Double-click it, or share the .app (zip it first)."
echo
echo " First launch: macOS Gatekeeper may say the app is from an"
echo " unidentified developer. Right-click the app -> Open, then"
echo " confirm, OR run:  xattr -dr com.apple.quarantine dist/PixelPDF.app"
echo "============================================================"
