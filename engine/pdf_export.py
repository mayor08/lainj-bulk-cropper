"""
engine/pdf_export.py
---------------------
Builds a print-ready PDF sheet: each included photo repeats by its copy
count, laid out in a grid on the chosen paper size with hairline cut
guides. Uses ReportLab, which works natively in physical units (cm/in),
so there's no px-to-physical rounding drift like there would be doing
this by hand in pixels.
"""

from __future__ import annotations
import io
from dataclasses import dataclass
from typing import List

import cv2
import numpy as np
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import inch, cm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.lib.utils import ImageReader

PAPER_SIZES = {
    "a4": A4,
    "letter": LETTER,
    "4x6": (4 * inch, 6 * inch),
}


@dataclass
class PdfTile:
    image_bgr: np.ndarray   # or BGRA; will be flattened to RGB for print
    width: float             # physical size in the given unit
    height: float
    unit: str                # "cm" | "in"
    copies: int = 1


def _unit_to_pt(value: float, unit: str) -> float:
    return value * inch if unit == "in" else value * cm


def _bgr_to_image_reader(img: np.ndarray) -> ImageReader:
    if img.shape[2] == 4:
        # Flatten transparency onto white for print (transparent PNGs aren't
        # meaningful on a printed page).
        b, g, r, a = cv2.split(img)
        af = a.astype(np.float32) / 255.0
        white = np.full_like(b, 255, dtype=np.float32)
        b = (b.astype(np.float32) * af + white * (1 - af)).astype(np.uint8)
        g = (g.astype(np.float32) * af + white * (1 - af)).astype(np.uint8)
        r = (r.astype(np.float32) * af + white * (1 - af)).astype(np.uint8)
        rgb = cv2.merge([r, g, b])
    else:
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    return ImageReader(io.BytesIO(buf.tobytes()))


def build_print_pdf(tiles: List[PdfTile], paper_key: str, margin_in: float = 0.25,
                     gap_in: float = 0.08) -> bytes:
    if not tiles:
        raise ValueError("No photos to place on the PDF.")

    page_w, page_h = PAPER_SIZES[paper_key]
    margin = margin_in * inch
    gap = gap_in * inch

    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=(page_w, page_h))

    # Flatten to a list of (tile) repeated by copies.
    flat: List[PdfTile] = []
    for t in tiles:
        flat.extend([t] * max(1, t.copies))

    tile_w = _unit_to_pt(flat[0].width, flat[0].unit)
    tile_h = _unit_to_pt(flat[0].height, flat[0].unit)
    cols = max(1, int((page_w - 2 * margin + gap) // (tile_w + gap)))
    rows = max(1, int((page_h - 2 * margin + gap) // (tile_h + gap)))

    idx = 0
    while idx < len(flat):
        for r in range(rows):
            if idx >= len(flat):
                break
            for col in range(cols):
                if idx >= len(flat):
                    break
                t = flat[idx]
                w_pt = _unit_to_pt(t.width, t.unit)
                h_pt = _unit_to_pt(t.height, t.unit)
                x = margin + col * (tile_w + gap)
                y = page_h - margin - (r + 1) * tile_h - r * gap
                reader = _bgr_to_image_reader(t.image_bgr)
                c.drawImage(reader, x, y, width=w_pt, height=h_pt)
                c.setLineWidth(0.3)
                c.setStrokeColorRGB(0.7, 0.7, 0.7)
                c.rect(x, y, w_pt, h_pt, stroke=1, fill=0)
                idx += 1
        if idx < len(flat):
            c.showPage()
    c.save()
    return buf.getvalue()
