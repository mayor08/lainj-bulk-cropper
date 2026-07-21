"""
engine/detection.py
--------------------
Face detection with two tiers:

1. Haar cascade (bundled inside opencv-python, zero setup, fully offline).
   Used for face box detection and as the guaranteed fallback. Good enough
   to drive automatic cropping.

2. MediaPipe FaceLandmarker (478-point mesh), used when its .task model
   file is present in models/face_landmarker.task. Gives much better face
   boxes plus real landmarks, which is what powers precise makeup
   placement and the skin mask. It is optional: the app runs and crops
   correctly without it, just without makeup/landmark-based skin masking.

   The model file is a one-time ~4MB download (see README / setup script)
   because it can't be bundled from this offline build environment.
"""

from __future__ import annotations
import os
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from .geometry import Rect

_HAAR_PATH = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_alt2.xml")
_haar_cascade = None


def _get_haar():
    global _haar_cascade
    if _haar_cascade is None:
        _haar_cascade = cv2.CascadeClassifier(_HAAR_PATH)
    return _haar_cascade


@dataclass
class FaceResult:
    box: Rect
    landmarks: Optional[np.ndarray] = None  # (N, 2) float array in source-pixel space, or None


def detect_face_haar(bgr_image: np.ndarray) -> Optional[FaceResult]:
    gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    cascade = _get_haar()
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(60, 60))
    if len(faces) == 0:
        return None
    # Pick the largest detected face (most likely the portrait subject).
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    return FaceResult(box=Rect(float(x), float(y), float(w), float(h)), landmarks=None)


# ---------------------------------------------------------------------
# Optional MediaPipe tier
# ---------------------------------------------------------------------
_mp_landmarker = None
_mp_unavailable = False
MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "face_landmarker.task")


def _get_mp_landmarker():
    global _mp_landmarker, _mp_unavailable
    if _mp_unavailable or _mp_landmarker is not None:
        return _mp_landmarker
    if not os.path.exists(MODEL_PATH):
        _mp_unavailable = True
        return None
    try:
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision as mp_vision
        options = mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=mp_vision.RunningMode.IMAGE,
            num_faces=1,
        )
        _mp_landmarker = mp_vision.FaceLandmarker.create_from_options(options)
    except Exception:
        _mp_unavailable = True
        _mp_landmarker = None
    return _mp_landmarker


def detect_face_mediapipe(bgr_image: np.ndarray) -> Optional[FaceResult]:
    landmarker = _get_mp_landmarker()
    if landmarker is None:
        return None
    import mediapipe as mp
    rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = landmarker.detect(mp_image)
    if not result.face_landmarks:
        return None
    h, w = bgr_image.shape[:2]
    pts = np.array([[lm.x * w, lm.y * h] for lm in result.face_landmarks[0]], dtype=np.float32)
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    box = Rect(float(x0), float(y0), float(x1 - x0), float(y1 - y0))
    return FaceResult(box=box, landmarks=pts)


def detect_face(bgr_image: np.ndarray, prefer_mediapipe: bool = True) -> Optional[FaceResult]:
    """Best available detector: MediaPipe landmarks if its model is
    installed, otherwise the always-available Haar cascade."""
    if prefer_mediapipe:
        result = detect_face_mediapipe(bgr_image)
        if result is not None:
            return result
    return detect_face_haar(bgr_image)


def mediapipe_available() -> bool:
    return _get_mp_landmarker() is not None
