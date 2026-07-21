"""
engine/filters.py
------------------
Pixel-level enhancement operating on BGR uint8 numpy arrays (OpenCV's
native layout). Everything here is vectorized numpy/OpenCV — no Python
per-pixel loops — so it scales to high-volume batches.
"""

from __future__ import annotations
import numpy as np
import cv2


def _to_float(img: np.ndarray) -> np.ndarray:
    return img.astype(np.float32)


def _to_uint8(img: np.ndarray) -> np.ndarray:
    return np.clip(img, 0, 255).astype(np.uint8)


def apply_brightness_contrast(img: np.ndarray, brightness: float, contrast: float) -> np.ndarray:
    """brightness, contrast in [-100, 100]."""
    if brightness == 0 and contrast == 0:
        return img
    b = brightness / 100.0 * 127.0
    c = 1.0 + contrast / 100.0
    out = _to_float(img)
    out = (out - 127.5) * c + 127.5 + b
    return _to_uint8(out)


def apply_saturation(img: np.ndarray, saturation: float) -> np.ndarray:
    """saturation in [-100, 100]; 0 = unchanged."""
    if saturation == 0:
        return img
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    factor = 1.0 + saturation / 100.0
    hsv[..., 1] = np.clip(hsv[..., 1] * factor, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def apply_vibrance(img: np.ndarray, vibrance: float) -> np.ndarray:
    """Saturation-aware boost: muted colors move more than already-vivid
    ones, so skin tones shift less than a flat background. vibrance in
    [-100, 100]."""
    if vibrance == 0:
        return img
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)
    s = hsv[..., 1] / 255.0
    amt = vibrance / 100.0
    factor = 1.0 + amt * (1.0 - s)
    hsv[..., 1] = np.clip(hsv[..., 1] * factor, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def unsharp_mask(img: np.ndarray, amount: float, radius: float) -> np.ndarray:
    """amount in [0, 100]; radius in pixels (blur sigma)."""
    if amount <= 0:
        return img
    blurred = cv2.GaussianBlur(img, (0, 0), sigmaX=radius)
    amt = amount / 100.0
    out = _to_float(img) + (_to_float(img) - _to_float(blurred)) * amt
    return _to_uint8(out)


def apply_clarity(img: np.ndarray, clarity: float) -> np.ndarray:
    """Local-contrast boost via a wide-radius unsharp mask. clarity in [0,100]."""
    return unsharp_mask(img, clarity * 0.6, radius=8.0)


def apply_sharpen(img: np.ndarray, sharpen: float) -> np.ndarray:
    """Fine-detail sharpening via a tight-radius unsharp mask. sharpen in [0,100]."""
    return unsharp_mask(img, sharpen, radius=1.4)


def apply_denoise(img: np.ndarray, denoise: float) -> np.ndarray:
    """denoise in [0, 100]. Uses OpenCV's edge-preserving fast Non-Local-Means
    denoiser, strength scaled by the slider."""
    if denoise <= 0:
        return img
    h = max(1.0, (denoise / 100.0) * 12.0)
    return cv2.fastNlMeansDenoisingColored(img, None, h, h, 7, 21)


def skin_mask(img_bgr: np.ndarray) -> np.ndarray:
    """Returns a float32 mask in [0,1], high where pixels look like skin
    tone, via YCrCb thresholding. Fast, and good enough to bias smoothing
    away from eyes/brows/lips/hair without needing full segmentation."""
    ycrcb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2YCrCb)
    lower = np.array([0, 133, 77], dtype=np.uint8)
    upper = np.array([255, 173, 127], dtype=np.uint8)
    mask = cv2.inRange(ycrcb, lower, upper).astype(np.float32) / 255.0
    mask = cv2.GaussianBlur(mask, (9, 9), 0)
    return mask


def apply_skin_smoothing(img: np.ndarray, amount: float) -> np.ndarray:
    """amount in [0, 100]. Bilateral-filters the whole frame (edge-preserving,
    so eyes/hair stay crisp) then blends it in only where the skin mask fires."""
    if amount <= 0:
        return img
    smoothed = cv2.bilateralFilter(img, d=9, sigmaColor=60, sigmaSpace=60)
    mask = skin_mask(img) * (amount / 100.0) * 0.9
    mask3 = mask[..., None]
    out = _to_float(img) * (1 - mask3) + _to_float(smoothed) * mask3
    return _to_uint8(out)


def apply_watermark(img: np.ndarray, text: str, opacity: float, color_bgr: tuple,
                     position: str = "center") -> np.ndarray:
    """opacity in [0,100]. position: center|bottom-right|bottom-center|top-left.
    'center' tiles the watermark diagonally across the frame."""
    if not text or opacity <= 0:
        return img
    h, w = img.shape[:2]
    overlay = img.copy()
    font = cv2.FONT_HERSHEY_DUPLEX
    font_scale = max(0.5, w / 700.0)
    thickness = max(1, int(font_scale * 2))
    alpha = max(0.0, min(1.0, opacity / 100.0))

    if position == "center":
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
        step_x, step_y = tw + int(font_scale * 80), th + int(font_scale * 120)
        tile = np.zeros((h + 2 * step_y, w + 2 * step_x, 3), dtype=np.uint8)
        for y in range(0, tile.shape[0], step_y):
            for x in range(0, tile.shape[1], step_x):
                cv2.putText(tile, text, (x, y), font, font_scale, color_bgr, thickness, cv2.LINE_AA)
        center = (tile.shape[1] // 2, tile.shape[0] // 2)
        rot = cv2.getRotationMatrix2D(center, 22, 1.0)
        tile = cv2.warpAffine(tile, rot, (tile.shape[1], tile.shape[0]))
        crop = tile[step_y:step_y + h, step_x:step_x + w]
        mask = (crop.sum(axis=2) > 0)
        overlay[mask] = crop[mask]
    else:
        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
        pad = int(w * 0.03)
        if position == "bottom-right":
            org = (w - tw - pad, h - pad)
        elif position == "bottom-center":
            org = ((w - tw) // 2, h - pad)
        elif position == "top-left":
            org = (pad, pad + th)
        else:
            org = (pad, h - pad)
        cv2.putText(overlay, text, org, font, font_scale, color_bgr, thickness, cv2.LINE_AA)

    return _to_uint8(_to_float(img) * (1 - alpha) + _to_float(overlay) * alpha)
