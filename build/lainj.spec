# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Lainj Bulk Photo Cropper.
# Build with:  pyinstaller build/lainj.spec   (run from the project root)
#
# mediapipe and opencv both ship compiled binaries and data files that
# PyInstaller can't discover just by scanning imports, so we use
# collect_all() for them (the officially recommended approach) instead of
# hand-picking hidden imports, which is what tends to produce a build
# that silently fails or produces a broken exe.

import sys
import os

try:
    from PyInstaller.utils.hooks import collect_all
except ImportError:
    print("ERROR: PyInstaller doesn't seem to be installed in this environment.")
    print("Run:  pip install -r requirements.txt")
    raise

block_cipher = None
project_root = os.path.abspath(os.path.join(os.path.dirname(SPEC), ".."))

datas = [
    (os.path.join(project_root, "assets"), "assets"),
]
binaries = []
hiddenimports = []

# Bundle downloaded optional models if present, so the built app ships with
# them already — otherwise the app looks for models/ next to itself at
# runtime and simply runs without the optional features until you add them.
models_dir = os.path.join(project_root, "models")
if os.path.isdir(models_dir):
    for fname in os.listdir(models_dir):
        if fname.endswith((".task", ".tflite")):
            datas.append((os.path.join(models_dir, fname), "models"))

# Pull in every data file / binary / submodule these packages need. This is
# the single most important part of this spec: skipping it is the most
# common reason a mediapipe- or opencv-using app fails to build or crashes
# immediately on launch with PyInstaller.
for pkg_name in ("mediapipe", "cv2", "reportlab"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg_name)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
        print(f"[lainj.spec] collected {pkg_name}: "
              f"{len(pkg_datas)} data, {len(pkg_binaries)} binaries, {len(pkg_hidden)} hidden imports")
    except Exception as e:
        print(f"[lainj.spec] WARNING: could not collect '{pkg_name}': {e}")
        print(f"[lainj.spec] Is it installed? Try:  pip install {pkg_name}")

a = Analysis(
    [os.path.join(project_root, "main.py")],
    pathex=[project_root],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

_icon_path = os.path.join(project_root, "assets", "logo.ico")

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="LainjBulkPhotoCropper",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    # console=True while we're getting the first build working: if the app
    # crashes on startup, this makes the actual Python error visible instead
    # of the window just silently vanishing. Flip to False once everything
    # is confirmed working, for a cleaner launch with no terminal window.
    console=True,
    icon=_icon_path if os.path.exists(_icon_path) else None,
)

# On macOS this produces a proper .app bundle; on Windows/Linux it's ignored
# by PyInstaller for onefile/onedir EXE builds and BUNDLE is skipped there.
if sys.platform == "darwin":
    _icns_path = os.path.join(project_root, "assets", "logo.icns")
    app = BUNDLE(
        exe,
        name="Lainj Bulk Photo Cropper.app",
        icon=_icns_path if os.path.exists(_icns_path) else None,
        bundle_identifier="com.lainj.bulkphotocropper",
    )
