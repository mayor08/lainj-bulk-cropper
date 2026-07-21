"""
engine/background.py
---------------------
Two tiers, same pattern as detection.py:

1. GrabCut (built into OpenCV, no model file, fully offline). Seeded from
   the detected face box so it knows roughly where the foreground is.
   Slower per-image and less precise on complex hair/edges than a trained
   segmentation net, but it works out of the box on any machine with just
   `pip install opencv-python`.

2. MediaPipe ImageSegmenter (selfie multiclass model), used when its
   .task file is present in models/selfie_segmenter.task. Faster and
   cleaner edges — recommended for high-volume batches (see README for
   the one-time model download).
"""

from __future__ import annotations
import os
import numpy as np
import cv2

from .geometry import Rect

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "selfie_multiclass_256x256.tflite")
_mp_segmenter = None
_mp_unavailable = False


def _get_mp_segmenter():
    global _mp_segmenter, _mp_unavailable
    if _mp_unavailable or _mp_segmenter is not None:
        return _mp_segmenter
    if not os.path.exists(MODEL_PATH):
        _mp_unavailable = True
        return None
    try:
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision
        options = mp_vision.ImageSegmenterOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=mp_vision.RunningMode.IMAGE,
            output_category_mask=True,
        )
        _mp_segmenter = mp_vision.ImageSegmenter.create_from_options(options)
    except Exception:
        _mp_unavailable = True
        _mp_segmenter = None
    return _mp_segmenter


def mediapipe_bg_available() -> bool:
    return _get_mp_segmenter() is not None


def _mask_via_mediapipe(bgr_image: np.ndarray) -> np.ndarray | None:
    segmenter = _get_mp_segmenter()
    if segmenter is None:
        return None
    import mediapipe as mp
    rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = segmenter.segment(mp_image)
    category_mask = result.category_mask.numpy_view()
    # Category 0 is background in MediaPipe's selfie multiclass model.
    mask = (category_mask != 0).astype(np.float32)
    return mask


def _mask_via_grabcut(bgr_image: np.ndarray, face_box: Rect | None) -> np.ndarray:
    h, w = bgr_image.shape[:2]
    mask = np.zeros((h, w), np.uint8)

    if face_box is not None:
        # Expand the face box into a generous person-shaped rectangle:
        # wider for shoulders, taller downward for the torso.
        fx, fy, fw, fh = face_box.x, face_box.y, face_box.w, face_box.h
        rect_x = max(0, int(fx - fw * 1.0))
        rect_y = max(0, int(fy - fh * 0.6))
        rect_w = min(w - rect_x, int(fw * 3.0))
        rect_h = min(h - rect_y, int(fh * 6.0))
    else:
        # No face: assume the subject occupies the central ~80% of the frame.
        rect_x, rect_y = int(w * 0.1), int(h * 0.05)
        rect_w, rect_h = int(w * 0.8), int(h * 0.9)

    rect = (rect_x, rect_y, max(1, rect_w), max(1, rect_h))
    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(bgr_image, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        # Degenerate rect (e.g. tiny image) — treat everything as foreground
        # rather than failing the whole photo.
        return np.ones((h, w), dtype=np.float32)
    fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 1, 0).astype(np.float32)
    return fg


def remove_background(bgr_image: np.ndarray, face_box: Rect | None,
                       mode: str = "transparent", bg_color_bgr=(255, 255, 255),
                       feather_px: int = 2, prefer_mediapipe: bool = True) -> np.ndarray:
    """Returns a BGRA image (transparent mode) or a BGR image composited
    onto a solid color (color mode)."""
    mask = None
    if prefer_mediapipe:
        mask = _mask_via_mediapipe(bgr_image)
    if mask is None:
        mask = _mask_via_grabcut(bgr_image, face_box)

    if feather_px > 0:
        mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=feather_px)
        mask = np.clip(mask, 0, 1)

    if mode == "color":
        color = np.array(bg_color_bgr, dtype=np.float32)
        mask3 = mask[..., None]
        out = bgr_image.astype(np.float32) * mask3 + color * (1 - mask3)
        return np.clip(out, 0, 255).astype(np.uint8)

    b, g, r = cv2.split(bgr_image)
    alpha = np.clip(mask * 255, 0, 255).astype(np.uint8)
    return cv2.merge([b, g, r, alpha])
