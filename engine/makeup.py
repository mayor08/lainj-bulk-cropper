"""
engine/makeup.py
-----------------
Lipstick / blush / eyeshadow, placed using MediaPipe's 478-point face mesh
landmarks (indices below are MediaPipe's standard topology). If no
landmarks are available for a photo (Haar-only fallback), makeup is
skipped for that photo rather than guessed — callers should surface that
via the status/notes column rather than silently doing nothing.
"""

from __future__ import annotations
import numpy as np
import cv2

# MediaPipe FaceMesh landmark index groups
LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269,
              267, 0, 37, 39, 40, 185]
LEFT_EYE_UPPER = [246, 161, 160, 159, 158, 157, 173, 33, 7, 163, 144, 145, 153, 154, 155]
RIGHT_EYE_UPPER = [466, 388, 387, 386, 385, 384, 398, 263, 249, 390, 373, 374, 380, 381, 382]
LEFT_CHEEK_ANCHOR = (234, 50)     # (jaw point, nose-side point)
RIGHT_CHEEK_ANCHOR = (454, 280)


def _paint_polygon(canvas: np.ndarray, points: np.ndarray, color_bgr, intensity: float, feather: int):
    layer = np.zeros(canvas.shape[:2], dtype=np.uint8)
    cv2.fillPoly(layer, [points.astype(np.int32)], 255)
    if feather > 0:
        layer = cv2.GaussianBlur(layer, (0, 0), sigmaX=feather)
    alpha = (layer.astype(np.float32) / 255.0) * (intensity / 100.0)
    alpha3 = alpha[..., None]
    color = np.array(color_bgr, dtype=np.float32)
    # Multiply blend keeps texture/shading of the underlying skin.
    blended = (canvas.astype(np.float32) / 255.0) * (color / 255.0) * 255.0
    out = canvas.astype(np.float32) * (1 - alpha3) + blended * alpha3
    return np.clip(out, 0, 255).astype(np.uint8)


def _paint_ellipse_gradient(canvas: np.ndarray, center, axes, color_bgr, intensity: float):
    layer = np.zeros(canvas.shape[:2], dtype=np.float32)
    cv2.ellipse(layer, center, axes, 0, 0, 360, 1.0, -1)
    layer = cv2.GaussianBlur(layer, (0, 0), sigmaX=max(axes) * 0.6)
    layer = layer / (layer.max() + 1e-6)
    alpha3 = (layer * (intensity / 100.0))[..., None]
    color = np.array(color_bgr, dtype=np.float32)
    blended = (canvas.astype(np.float32) / 255.0) * (color / 255.0) * 255.0
    out = canvas.astype(np.float32) * (1 - alpha3) + blended * alpha3
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_makeup(img: np.ndarray, landmarks: np.ndarray | None, settings: dict) -> np.ndarray:
    """settings = {
        'lipstick': {'on': bool, 'color_bgr': (b,g,r), 'intensity': 0-100},
        'blush':    {...}, 'eyeshadow': {...}
    }
    landmarks: (478, 2) array in this image's pixel space, or None.
    """
    if landmarks is None:
        return img
    out = img.copy()

    lip = settings.get("lipstick", {})
    if lip.get("on"):
        pts = landmarks[LIPS_OUTER]
        out = _paint_polygon(out, pts, lip["color_bgr"], lip.get("intensity", 45) * 0.75, feather=2)

    eye = settings.get("eyeshadow", {})
    if eye.get("on"):
        for idx_group in (LEFT_EYE_UPPER, RIGHT_EYE_UPPER):
            pts = landmarks[idx_group]
            # Lift the eyelid points upward to approximate the eyeshadow zone.
            lifted = pts.copy()
            eye_h = pts[:, 1].max() - pts[:, 1].min() + 1
            lifted[:, 1] -= eye_h * 1.4
            region = np.vstack([pts, lifted[::-1]])
            out = _paint_polygon(out, region, eye["color_bgr"], eye.get("intensity", 30) * 0.55, feather=6)

    blush = settings.get("blush", {})
    if blush.get("on"):
        h, w = img.shape[:2]
        for jaw_idx, nose_idx in (LEFT_CHEEK_ANCHOR, RIGHT_CHEEK_ANCHOR):
            jaw_pt, nose_pt = landmarks[jaw_idx], landmarks[nose_idx]
            cx = int((jaw_pt[0] + nose_pt[0]) / 2)
            cy = int((jaw_pt[1] + nose_pt[1]) / 2 + abs(jaw_pt[1] - nose_pt[1]) * 0.15)
            rx = max(6, int(abs(jaw_pt[0] - nose_pt[0]) * 0.55))
            ry = max(4, int(rx * 0.75))
            out = _paint_ellipse_gradient(out, (cx, cy), (rx, ry), blush["color_bgr"], blush.get("intensity", 30) * 0.5)

    return out
