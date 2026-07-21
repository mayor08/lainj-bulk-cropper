"""
engine/geometry.py
------------------
Unit conversion and crop-rectangle math shared by the whole pipeline.

Core idea: the user specifies a physical crop size (cm or in) and a
resolution (dpi). Those two numbers fully determine the output pixel
size AND a fixed px-per-mm scale, because output_px = size_mm * dpi/25.4
along both axes. That constant (px-per-mm) is what lets us place mm-based
margins around a detected face without any guessing about the source
photo's physical size.
"""

from __future__ import annotations
from dataclasses import dataclass, field

MM_PER_INCH = 25.4


def to_mm(value: float, unit: str) -> float:
    return value * MM_PER_INCH if unit == "in" else value * 10.0


def px_per_mm(dpi: float) -> float:
    return dpi / MM_PER_INCH


@dataclass
class Margins:
    top: float = 8.0
    bottom: float = 10.0
    left: float = 10.0
    right: float = 10.0


@dataclass
class CropSpec:
    width: float = 3.5
    height: float = 4.5
    unit: str = "cm"       # "cm" | "in"
    dpi: int = 300
    margins: Margins = field(default_factory=Margins)

    def output_size_px(self) -> tuple[int, int]:
        w_mm = to_mm(self.width, self.unit)
        h_mm = to_mm(self.height, self.unit)
        ppmm = px_per_mm(self.dpi)
        return round(w_mm * ppmm), round(h_mm * ppmm)

    def ratio(self) -> float:
        w, h = self.output_size_px()
        return w / h


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    def as_int_tuple(self) -> tuple[int, int, int, int]:
        return int(round(self.x)), int(round(self.y)), int(round(self.w)), int(round(self.h))


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def clamp_crop_to_image(crop: Rect, img_w: int, img_h: int) -> Rect:
    w, h = crop.w, crop.h
    scale_down = min(1.0, img_w / w if w else 1.0, img_h / h if h else 1.0)
    if scale_down < 1.0:
        w *= scale_down
        h *= scale_down
    x = clamp(crop.x, 0, max(0.0, img_w - w))
    y = clamp(crop.y, 0, max(0.0, img_h - h))
    w = min(w, img_w)
    h = min(h, img_h)
    return Rect(x, y, w, h)


def centered_crop_at_ratio(img_w: int, img_h: int, ratio: float) -> Rect:
    """Fallback used when no face was detected: largest centered box at the
    target aspect ratio that fits inside the source frame."""
    src_ratio = img_w / img_h
    if src_ratio > ratio:
        h = img_h
        w = h * ratio
    else:
        w = img_w
        h = w / ratio
    return Rect((img_w - w) / 2, (img_h - h) / 2, w, h)


def auto_crop_from_face(face_box: Rect, img_w: int, img_h: int, spec: CropSpec) -> Rect:
    """Compute the source-pixel crop rectangle so that, once scaled to the
    output pixel size, the face sits with the requested mm margins from
    each crop edge. Horizontal centering biases toward the larger side if
    left/right margins differ; vertical placement anchors the top margin."""
    out_w, out_h = spec.output_size_px()
    ratio = out_w / out_h

    if face_box is None:
        return centered_crop_at_ratio(img_w, img_h, ratio)

    ppmm = px_per_mm(spec.dpi)
    top_px = spec.margins.top * ppmm
    bottom_px = spec.margins.bottom * ppmm
    left_px = spec.margins.left * ppmm
    right_px = spec.margins.right * ppmm

    target_face_out_h = max(4.0, out_h - top_px - bottom_px)
    scale = target_face_out_h / face_box.h  # output px per source px

    crop_w_src = out_w / scale
    crop_h_src = out_h / scale

    face_cx = face_box.x + face_box.w / 2
    crop_x = face_cx - crop_w_src / 2 + ((left_px - right_px) / scale) / 2
    crop_y = face_box.y - top_px / scale

    return clamp_crop_to_image(Rect(crop_x, crop_y, crop_w_src, crop_h_src), img_w, img_h)


def reflow_crop_to_ratio(crop: Rect, ratio: float, img_w: int, img_h: int) -> Rect:
    """Re-fit an existing (possibly hand-dragged) crop to a new aspect ratio,
    anchored on its own center — used when the user changes crop size after
    already having nudged the box by hand."""
    cx, cy = crop.x + crop.w / 2, crop.y + crop.h / 2
    w, h = crop.w, crop.h
    if w / h > ratio:
        w = h * ratio
    else:
        h = w / ratio
    return clamp_crop_to_image(Rect(cx - w / 2, cy - h / 2, w, h), img_w, img_h)
