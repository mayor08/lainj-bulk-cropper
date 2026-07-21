"""
engine/batch.py
----------------
High-volume batch runner. Uses a thread pool rather than a process pool:
OpenCV/NumPy release the GIL during their C-level work, so threads still
get real multi-core parallelism here, while avoiding the cost of pickling
large image arrays across process boundaries (which would dominate at
high volume). Each PhotoJob tracks its own success/failure independently
so one bad photo never stops the batch.
"""

from __future__ import annotations
import os
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Optional

import cv2
import numpy as np

from .pipeline import process_photo, PhotoSettings, NoFaceDetectedError
from .geometry import Rect


@dataclass
class PhotoJob:
    path: str
    name: str
    settings: PhotoSettings
    manual_crop: Optional[Rect] = None
    status: str = "pending"          # pending | processing | done | error
    error: Optional[str] = None
    result: Optional[np.ndarray] = None
    output_format_used: Optional[str] = None


def _read_image(path: str) -> np.ndarray:
    # imdecode via np.fromfile handles unicode paths correctly on Windows,
    # which cv2.imread can silently fail on.
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise IOError(f"Could not read image file: {path}")
    return img


def _write_image(path: str, img: np.ndarray, fmt: str, quality: int) -> None:
    ext = ".png" if fmt == "png" else ".jpg"
    params = [] if fmt == "png" else [cv2.IMWRITE_JPEG_QUALITY, int(quality)]
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise IOError(f"Failed to encode output image for {path}")
    buf.tofile(path if path.lower().endswith(ext) else path + ext)


def _run_one(job: PhotoJob) -> PhotoJob:
    job.status = "processing"
    try:
        img = _read_image(job.path)
        fmt = job.settings.output.format
        if job.settings.background.on and job.settings.background.mode == "transparent" and fmt == "jpg":
            fmt = "png"  # preserve transparency
        out = process_photo(img, job.settings, manual_crop=job.manual_crop)
        job.result = out
        job.output_format_used = fmt
        job.status = "done"
        job.error = None
    except NoFaceDetectedError as e:
        job.status = "error"
        job.error = str(e)
    except Exception as e:
        job.status = "error"
        job.error = f"{type(e).__name__}: {e}"
        traceback.print_exc()
    return job


def run_batch(jobs: list[PhotoJob], max_workers: Optional[int] = None,
              on_progress: Optional[Callable[[int, int, PhotoJob], None]] = None) -> list[PhotoJob]:
    """Processes all jobs in parallel, calling on_progress(done_count, total, job)
    after each one completes (in whatever order they finish, not necessarily
    the input order — callers that need order should key off job.path)."""
    total = len(jobs)
    if max_workers is None:
        max_workers = max(1, min(32, (os.cpu_count() or 4)))
    done = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(_run_one, job): job for job in jobs}
        for future in as_completed(futures):
            job = future.result()
            done += 1
            if on_progress:
                on_progress(done, total, job)
    return jobs


def output_filename(job: PhotoJob) -> str:
    base, _ = os.path.splitext(job.name)
    ext = {"pdf": "pdf", "png": "png"}.get(job.output_format_used, "jpg")
    return f"{base}{job.settings.output.suffix or ''}.{ext}"


def save_results(jobs: list[PhotoJob], output_dir: str) -> list[str]:
    """Writes every successfully processed job to output_dir. Returns the
    list of files written."""
    os.makedirs(output_dir, exist_ok=True)
    written = []
    for job in jobs:
        if job.status != "done" or job.result is None or job.output_format_used == "pdf":
            continue
        fname = output_filename(job)
        out_path = os.path.join(output_dir, fname)
        _write_image(out_path, job.result, job.output_format_used, job.settings.output.quality)
        written.append(out_path)
    return written
