"""
tests/test_engine.py
----------------------
A self-contained smoke test for the processing engine (crop geometry,
filters, makeup, background removal, PDF export, and the batch runner).
It does not require PySide6 or any GUI — only the same dependencies as
the engine itself (numpy, opencv-python, reportlab; mediapipe is
optional and skipped gracefully if not importable).

Run after `pip install -r requirements.txt`:

    python tests/test_engine.py

Every check prints its own PASS/assert result; the script exits non-zero
on the first failure.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import cv2


def test_geometry():
    from engine.geometry import CropSpec, Margins, Rect, auto_crop_from_face, px_per_mm

    spec = CropSpec(width=3.5, height=4.5, unit="cm", dpi=300,
                     margins=Margins(top=8, bottom=10, left=10, right=10))
    out_w, out_h = spec.output_size_px()
    assert out_w == round(35 * 300 / 25.4) and out_h == round(45 * 300 / 25.4)

    img_w, img_h = 4000, 3000
    face = Rect(x=1800, y=900, w=400, h=500)
    crop = auto_crop_from_face(face, img_w, img_h, spec)

    ppmm = px_per_mm(300)
    scale = out_h / crop.h
    face_h_out = face.h * scale
    expected = out_h - 8 * ppmm - 10 * ppmm
    assert abs(face_h_out - expected) < 1.0
    print("[PASS] geometry: crop math matches expected mm margins")


def test_filters():
    from engine import filters as F
    img = np.random.randint(80, 180, (300, 400, 3), dtype=np.uint8)

    assert F.apply_brightness_contrast(img, 50, 0).mean() > img.mean()
    assert F.apply_brightness_contrast(img, -50, 0).mean() < img.mean()
    assert F.apply_brightness_contrast(img, 0, 80).std() > img.std()
    assert F.apply_denoise(img, 60).std() <= img.std()
    mask = F.skin_mask(img)
    assert mask.shape == (300, 400) and 0.0 <= mask.min() and mask.max() <= 1.0
    wm = F.apply_watermark(img.copy(), "PROOF", 40, (255, 255, 255), "center")
    assert np.abs(wm.astype(int) - img.astype(int)).sum() > 0
    print("[PASS] filters: brightness/contrast/denoise/skin-mask/watermark behave correctly")


def test_background_removal():
    from engine.background import remove_background
    from engine.geometry import Rect

    img = np.full((400, 300, 3), (200, 200, 200), dtype=np.uint8)
    cv2.ellipse(img, (150, 220), (80, 140), 0, 0, 360, (60, 90, 140), -1)
    face = Rect(x=110, y=110, w=80, h=100)

    out = remove_background(img, face, mode="transparent", feather_px=2)
    assert out.shape == (400, 300, 4)
    assert out[220, 150, 3] > 150   # foreground center stays opaque
    assert out[10, 10, 3] < 100     # background corner goes transparent
    print("[PASS] background removal: foreground/background separated correctly")


def test_pdf_export():
    from engine.pdf_export import build_print_pdf, PdfTile
    img = np.full((531, 413, 3), (60, 60, 220), dtype=np.uint8)
    tiles = [PdfTile(image_bgr=img, width=3.5, height=4.5, unit="cm", copies=3)]
    pdf_bytes = build_print_pdf(tiles, paper_key="a4")
    assert pdf_bytes[:4] == b"%PDF"
    print("[PASS] PDF export: valid PDF produced")


def test_pipeline_and_batch():
    from engine.pipeline import process_photo, PhotoSettings, NoFaceDetectedError
    from engine.geometry import CropSpec, Margins, Rect
    from engine.detection import FaceResult
    from engine.batch import PhotoJob, run_batch, save_results

    img = np.full((3000, 4000, 3), (210, 200, 190), dtype=np.uint8)
    cv2.ellipse(img, (2000, 1400), (500, 650), 0, 0, 360, (150, 170, 190), -1)
    settings = PhotoSettings()
    settings.crop = CropSpec(width=3.5, height=4.5, unit="cm", dpi=300, margins=Margins(8, 10, 10, 10))
    fake_face = FaceResult(box=Rect(1800, 900, 400, 500), landmarks=None)
    out = process_photo(img, settings, cached_face=fake_face)
    expected_w, expected_h = settings.crop.output_size_px()
    assert out.shape[0] == expected_h and out.shape[1] == expected_w
    print("[PASS] pipeline: single-photo processing produces correctly sized output")

    tmpdir = tempfile.mkdtemp()
    paths = []
    for i in range(10):
        p = os.path.join(tmpdir, f"photo_{i:02d}.jpg")
        cv2.imwrite(p, img)
        paths.append(p)
    jobs = [PhotoJob(path=p, name=os.path.basename(p), settings=PhotoSettings()) for p in paths]
    result_jobs = run_batch(jobs, max_workers=4)
    ok = [j for j in result_jobs if j.status == "done"]
    assert len(ok) == 10
    written = save_results(result_jobs, os.path.join(tmpdir, "out"))
    assert len(written) == 10
    print("[PASS] batch: 10-photo batch processed and saved successfully")


def main():
    test_geometry()
    test_filters()
    test_background_removal()
    test_pdf_export()
    test_pipeline_and_batch()
    print("\nALL ENGINE TESTS PASSED.")


if __name__ == "__main__":
    main()
