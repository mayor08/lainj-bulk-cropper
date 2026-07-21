#!/usr/bin/env bash
# Build the standalone app for Lainj Bulk Photo Cropper on macOS or Linux.
# Run FROM macOS to get a .app bundle, or from Linux to get a Linux binary
# (PyInstaller cannot cross-compile — build on the OS you want the output
# for). Run this from the project root: bash build/build_mac.sh

set -e
echo "=== Lainj Bulk Photo Cropper - macOS/Linux build ==="

if ! command -v python3 &> /dev/null; then
    echo "python3 was not found. Install Python 3.10-3.12 first:"
    echo "  macOS:  https://www.python.org/downloads/  (or: brew install python)"
    echo "  Linux:  use your distro's package manager"
    exit 1
fi

echo
echo "[1/4] Creating a virtual environment (.venv)..."
python3 -m venv .venv
source .venv/bin/activate

echo
echo "[2/4] Installing dependencies (this can take a few minutes)..."
pip install --upgrade pip
pip install -r requirements.txt

echo
echo "[3/4] Downloading optional AI models (face landmarks + background removal)..."
python download_models.py

echo
echo "[4/4] Building the app with PyInstaller..."
pyinstaller build/lainj.spec --noconfirm --distpath dist --workpath build/work

echo
if [ -d "dist/Lainj Bulk Photo Cropper.app" ]; then
    echo "SUCCESS. Your app is at: dist/Lainj Bulk Photo Cropper.app"
    echo "Drag it into /Applications, or zip it up to move it to another Mac."
elif [ -f "dist/LainjBulkPhotoCropper/LainjBulkPhotoCropper" ]; then
    echo "SUCCESS. Your app is at: dist/LainjBulkPhotoCropper/LainjBulkPhotoCropper"
else
    echo "Build finished, but the expected output wasn't found — check the log above for errors."
fi
