# Lainj Bulk Photo Cropper — Desktop Edition
**Crop Smarter. Finish Faster.**

A native desktop app (PySide6/Qt) for high-volume batch photo cropping and
retouching, built to be compiled into a real, installable `.exe` (Windows)
or `.app` (macOS). Everything runs locally — no photo ever leaves your
computer, and no internet is required to *use* the app (only, optionally,
to download two AI model files once).

---

## Important — read this first

I built and **genuinely tested the entire processing engine** (crop math,
face detection, enhancement filters, skin smoothing, makeup, background
removal, PDF export, and the batch runner) in the environment I have —
every one of those modules ran real computations against real pixel data
and passed. You can re-run those exact tests yourself: see
[Verifying your install](#verifying-your-install) below.

What I could **not** do in my environment: install or run PySide6 (the GUI
toolkit) or produce an actual compiled `.exe`/`.app`, because that
environment has no internet access and no Windows/macOS to build on. The
GUI code (`gui/`) is written to the standard, documented PySide6 API and
passes static analysis (every widget and signal reference resolves
correctly), but it has not been visually run. **Please build it and try
it, and tell me about anything that looks or behaves wrong — I'll fix it
immediately.**

---

## Simplest way to install (Windows) — one double-click, ever

1. Unzip this folder anywhere.
2. Double-click **`build\Install_Lainj.bat`**.

That's it. It will (automatically, no other clicks needed):
- install Python for your user account if you don't already have it
- install the app's dependencies
- download the two optional AI models
- build `LainjBulkPhotoCropper.exe`
- **put a "Lainj Bulk Photo Cropper" icon on your Desktop**
- open the app

The first run takes a few minutes (mostly downloading/building). Every run
after that, you just **double-click the Desktop icon** — no Python, no
terminal, no scripts. That icon *is* your standalone app from then on.

**Why this isn't a plain .exe already sitting in the download**: building
a Windows `.exe` has to happen on a Windows machine with internet access
(to fetch Python packages) — I don't have either in the environment I
build in. `Install_Lainj.bat` does that build for you, once, right on
your own computer, which is the closest thing to "just click it" that's
actually possible without me having a Windows machine on hand. After it
runs once, the result — your Desktop icon — behaves exactly like a
normal installed program.

---

## Manual quick start (run from source, no building required)

1. Install **Python 3.10–3.12** from [python.org](https://www.python.org/downloads/)
   (on Windows, tick "Add python.exe to PATH" during setup).
2. Open a terminal in this folder and run:
   ```
   python -m venv .venv
   ```
   Windows: `.venv\Scripts\activate` &nbsp;•&nbsp; macOS/Linux: `source .venv/bin/activate`
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. (Optional, recommended) Download the two AI models that unlock precise
   makeup placement and faster background removal:
   ```
   python download_models.py
   ```
5. Verify everything works on your machine:
   ```
   python tests/test_engine.py
   ```
   You should see six `[PASS]` lines and `ALL ENGINE TESTS PASSED.`
6. Run the app:
   ```
   python main.py
   ```

## Building the installable .exe / .app

The simplest path for Windows is `build\Install_Lainj.bat` above — it does
everything and leaves you with a Desktop icon.

If you'd rather control where the output goes (e.g. to copy the built
folder to other PCs yourself instead of using a Desktop shortcut), use
the manual scripts below. Same rule applies either way: PyInstaller can't
cross-compile — build **on** the OS you want the output **for**.

- **Windows `.exe`**: double-click `build\build_windows.bat` (or run it
  from Command Prompt). It creates a venv, installs dependencies,
  downloads the optional models, and runs PyInstaller. The result is
  `dist\LainjBulkPhotoCropper\LainjBulkPhotoCropper.exe` — copy that whole
  folder to any Windows PC to run it there, no Python install needed.
- **macOS `.app`**: run `bash build/build_mac.sh` in Terminal from this
  folder. Result: `dist/Lainj Bulk Photo Cropper.app` — drag it into
  Applications.

If you want a proper Windows installer (not just a folder to copy), feed
the `dist\LainjBulkPhotoCropper` folder to a tool like
[Inno Setup](https://jrsoftware.org/isinfo.php) — that's a separate,
optional step I didn't automate here.

---

## What it does

- **Source**: pick a whole folder or add individual photos.
- **Auto face detection**: Haar cascade (bundled, zero setup) by default;
  upgrades automatically to MediaPipe's 478-point face mesh if you ran
  `download_models.py` — that also unlocks makeup and a more precise skin
  mask.
- **Millimeter margins**: top/bottom/left/right distance from the face to
  the crop edge; the math is unit-correct (verified — see tests).
- **Drag/resize crop box** on the canvas; manual edits override
  auto-placement per photo, aspect ratio stays locked.
- **Crop size in cm or inches**, with a dpi setting that determines exact
  output pixel dimensions.
- **Enhancement**: brightness, contrast, clarity, vibrance, saturation —
  all vectorized NumPy/OpenCV, not per-pixel Python loops, so it scales.
- **Repair**: sharpen (unsharp mask) and denoise (edge-preserving
  fastNlMeansDenoising).
- **Skin smoothing**: bilateral filter blended in only over detected skin
  tone, so eyes/brows/hair stay sharp.
- **Makeup**: lipstick, blush, eyeshadow, placed from face-mesh
  landmarks (needs the optional model — see above).
- **ID photo mode**: quick size presets + a print-clarity finishing pass.
- **Background removal**: GrabCut by default (fully offline); MediaPipe
  selfie segmentation automatically used instead if its model is present
  — faster and cleaner edges, recommended for high-volume batches.
- **Print-ready PDF**: pick which photos and how many copies of each, on
  A4 / Letter / 4×6in sheets with cut guides, built with ReportLab
  (true physical units, no px-rounding drift).
- **Output format**: JPG, PNG, or PDF. **Output folder**: a real folder
  on disk, chosen with the native OS file dialog.
- **High volume**: the batch runner uses a thread pool sized to your CPU
  core count; OpenCV/NumPy release Python's GIL during their C-level
  work, so you get real multi-core throughput without the overhead of
  shipping large images between processes.
- **Per-photo success/failure tracking**, with the reason shown for any
  failure, plus running success/failed/pending counts.
- **Filename suffix** for processed photos.
- **Watermark**: text, opacity, color, position (including a tiled
  diagonal mode).
- **Apply to Current vs Apply to All**.
- **Works on different computers**: it's a normal installed desktop app,
  no browser, no server, no account.

## Verifying your install

```
python tests/test_engine.py
```

This runs the exact same checks I ran while building this — crop-math
correctness against known numbers, real brightness/contrast/denoise
pixel-value assertions, background-removal foreground/background
separation, PDF validity, and a 10-photo parallel batch run with
save-to-disk. If any of these fail on your machine, that tells us exactly
where to look.

## Project layout

```
engine/           processing engine — no GUI dependency, fully unit-testable
  geometry.py      crop-rectangle math (mm margins <-> pixels)
  detection.py     face detection (Haar fallback + optional MediaPipe)
  filters.py       brightness/contrast/clarity/vibrance/saturation/sharpen/denoise/skin
  makeup.py        lipstick/blush/eyeshadow via landmark polygons
  background.py    background removal (GrabCut fallback + optional MediaPipe)
  pdf_export.py    print-ready PDF sheet builder (ReportLab)
  pipeline.py       orchestrates the full per-photo processing order
  batch.py           thread-pooled batch runner + status tracking
gui/               PySide6 desktop UI
  main_window.py, crop_view.py, export_dialog.py, widgets.py, workers.py, theme.py, state.py
tests/
  test_engine.py    run this to verify the engine on your machine
assets/logo.png    your logo, used as the window/app icon
models/            optional MediaPipe model files go here (see download_models.py)
build/             PyInstaller spec + Windows/macOS build scripts
main.py            entry point (python main.py)
download_models.py  fetches the two optional AI model files
requirements.txt
```

## Honest limitations

- No cross-compiling: build the `.exe` on Windows, the `.app` on macOS.
- The default face detector (Haar cascade) and default background
  remover (GrabCut) are deliberately the always-offline options; they're
  solid but not state-of-the-art. Run `download_models.py` once for
  meaningfully better accuracy and speed — this is the single biggest
  quality lever if results look rough.
- Makeup requires the optional face-mesh model; without it, makeup
  toggles are simply no-ops (photos process fine, just without makeup).
- I have not been able to visually run the GUI myself in this build
  environment — please treat the first run as a beta and report anything
  off; I'll fix it fast.
