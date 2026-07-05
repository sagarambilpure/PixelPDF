#!/usr/bin/env bash
# =====================================================================
#  Build a standalone PixelPDF app for Linux.
#  Produces:  dist/PixelPDF/PixelPDF   (share the whole PixelPDF folder)
#
#  Run this ON LINUX (you cannot build a Linux app from Windows/macOS).
#
#  Prerequisites to BUILD (not to run the finished app):
#    * Python 3.10+  and  python3-venv
#    * Basic Qt runtime libs are bundled by PyInstaller, but on minimal
#      systems you may also need:  libxcb-cursor0  libegl1  libgl1
# =====================================================================
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
echo "Using Python: $($PY --version)"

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
echo " Done.  Your app is in:  dist/PixelPDF/"
echo " Share the ENTIRE 'PixelPDF' folder. Run ./PixelPDF inside it."
echo "============================================================"
