"""
engine/pipeline.py
-------------------
Orchestrates the full per-photo transformation in a fixed, documented
order, given a PhotoJob (source image + geometry + all settings).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
import cv2

from .geometry import CropSpec, Rect, auto_crop_from_face
from .detection import detect_face, FaceResult
from . import filters as F
from . import makeup as MK
from .background import remove_background


@dataclass
class EnhanceSettings:
    brightness: float = 0
    contrast: float = 0
    clarity: float = 0
    vibrance: float = 0
    saturation: float = 0
    sharpen: float = 0
    denoise: float = 0


@dataclass
class MakeupSettings:
    lipstick: dict = field(default_factory=lambda: {"on": False, "color_bgr": (77, 56, 181), "intensity": 45})
    blush: dict = field(default_factory=lambda: {"on": False, "color_bgr": (143, 118, 224), "intensity": 30})
    eyeshadow: dict = field(default_factory=lambda: {"on": False, "color_bgr": (142, 92, 122), "intensity": 30})


@dataclass
class BackgroundSettings:
    on: bool = False
    mode: str = "transparent"      # "transparent" | "color"
    color_bgr: tuple = (255, 255, 255)
    feather: int = 2


@dataclass
class WatermarkSettings:
    on: bool = False
    text: str = "PROOF"
    opacity: float = 30
    color_bgr: tuple = (255, 255, 255)
    position: str = "center"


@dataclass
class OutputSettings:
    suffix: str = "_cropped"
    format: str = "jpg"           # "jpg" | "png" | "pdf"
    quality: int = 92


@dataclass
class PhotoSettings:
    crop: CropSpec = field(default_factory=CropSpec)
    enhance: EnhanceSettings = field(default_factory=EnhanceSettings)
    skin_smooth: float = 0
    makeup: MakeupSettings = field(default_factory=MakeupSettings)
    id_clarity: bool = False
    require_face: bool = False
    background: BackgroundSettings = field(default_factory=BackgroundSettings)
    watermark: WatermarkSettings = field(default_factory=WatermarkSettings)
    output: OutputSettings = field(default_factory=OutputSettings)


class NoFaceDetectedError(Exception):
    pass


def apply_id_clarity_finish(img: np.ndarray) -> np.ndarray:
    """Light, print-tuned normalization + modest sharpen for small ID prints."""
    out = F.apply_brightness_contrast(img, brightness=3, contrast=6)
    out = F.apply_saturation(out, 2)
    out = F.unsharp_mask(out, amount=35, radius=1.2)
    return out


def process_photo(bgr_image: np.ndarray, settings: PhotoSettings,
                   manual_crop: Optional[Rect] = None,
                   cached_face: Optional[FaceResult] = None) -> np.ndarray:
    """Runs the full pipeline and returns the final output image (BGR or
    BGRA if background removal was applied)."""
    face = cached_face if cached_face is not None else detect_face(bgr_image)

    if settings.require_face and face is None:
        raise NoFaceDetectedError(
            'No face detected — use a manual crop or turn off "Require a detected face".'
        )

    img_h, img_w = bgr_image.shape[:2]
    if manual_crop is not None:
        crop = manual_crop
    else:
        crop = auto_crop_from_face(face.box if face else None, img_w, img_h, settings.crop)

    out_w, out_h = settings.crop.output_size_px()
    cx, cy, cw, ch = crop.as_int_tuple()
    cw, ch = max(1, cw), max(1, ch)
    region = bgr_image[cy:cy + ch, cx:cx + cw]
    canvas = cv2.resize(region, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)

    scale = out_w / crop.w
    landmarks_out = None
    if face is not None and face.landmarks is not None:
        landmarks_out = (face.landmarks - [crop.x, crop.y]) * scale

    e = settings.enhance
    canvas = F.apply_denoise(canvas, e.denoise)
    canvas = F.apply_brightness_contrast(canvas, e.brightness, e.contrast)
    canvas = F.apply_saturation(canvas, e.saturation)
    canvas = F.apply_vibrance(canvas, e.vibrance)
    canvas = F.apply_clarity(canvas, e.clarity)
    canvas = F.apply_sharpen(canvas, e.sharpen)

    if settings.skin_smooth > 0:
        canvas = F.apply_skin_smoothing(canvas, settings.skin_smooth)

    if landmarks_out is not None:
        makeup_dict = {
            "lipstick": settings.makeup.lipstick,
            "blush": settings.makeup.blush,
            "eyeshadow": settings.makeup.eyeshadow,
        }
        canvas = MK.apply_makeup(canvas, landmarks_out, makeup_dict)

    if settings.id_clarity:
        canvas = apply_id_clarity_finish(canvas)

    if settings.background.on:
        face_box_out = None
        if face is not None:
            fb = face.box
            face_box_out = Rect((fb.x - crop.x) * scale, (fb.y - crop.y) * scale, fb.w * scale, fb.h * scale)
        canvas = remove_background(
            canvas, face_box_out,
            mode=settings.background.mode,
            bg_color_bgr=settings.background.color_bgr,
            feather_px=settings.background.feather,
        )

    if settings.watermark.on:
        if canvas.shape[2] == 4:
            bgr_part = canvas[..., :3]
            bgr_part = F.apply_watermark(bgr_part, settings.watermark.text, settings.watermark.opacity,
                                          settings.watermark.color_bgr, settings.watermark.position)
            canvas = np.dstack([bgr_part, canvas[..., 3]])
        else:
            canvas = F.apply_watermark(canvas, settings.watermark.text, settings.watermark.opacity,
                                        settings.watermark.color_bgr, settings.watermark.position)

    return canvas
