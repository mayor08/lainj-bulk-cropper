"""
gui/state.py
-------------
GUI-side data model: one PhotoItem per loaded photo, plus small helpers
for cloning PhotoSettings (used by "Apply to Current" to snapshot the
global settings as a per-photo override).
"""

from __future__ import annotations
import copy
import os
import uuid
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from engine.pipeline import PhotoSettings
from engine.geometry import Rect
from engine.detection import FaceResult


@dataclass
class PhotoItem:
    id: str
    path: str
    name: str
    image: np.ndarray                    # BGR uint8, full resolution
    width: int
    height: int
    face: Optional[FaceResult] = None
    crop: Optional[Rect] = None
    crop_is_manual: bool = False
    overrides: Optional[PhotoSettings] = None
    status: str = "pending"               # pending | processing | done | error
    error: Optional[str] = None
    result: Optional[np.ndarray] = None
    output_format_used: Optional[str] = None
    copies: int = 1
    thumb: Optional[np.ndarray] = None    # small BGR thumbnail for the filmstrip


def make_photo_item(path: str, image: np.ndarray) -> PhotoItem:
    h, w = image.shape[:2]
    import cv2
    thumb_h = 64
    thumb_w = max(1, int(w * thumb_h / h))
    thumb = cv2.resize(image, (thumb_w, thumb_h), interpolation=cv2.INTER_AREA)
    return PhotoItem(
        id=str(uuid.uuid4()),
        path=path,
        name=os.path.basename(path),
        image=image,
        width=w, height=h,
        thumb=thumb,
    )


def clone_settings(settings: PhotoSettings) -> PhotoSettings:
    return copy.deepcopy(settings)


def settings_for(photo: Optional[PhotoItem], global_settings: PhotoSettings) -> PhotoSettings:
    if photo is not None and photo.overrides is not None:
        return photo.overrides
    return global_settings
