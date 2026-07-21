"""
gui/workers.py
---------------
QThread workers so face detection and batch processing never block the
UI thread. Both report progress via Qt signals, which are automatically
queued onto the GUI thread when connected across threads (the default
Qt::AutoConnection behavior), so slots can safely touch widgets.
"""

from __future__ import annotations
from PySide6.QtCore import QThread, Signal

from engine.detection import detect_face
from engine.batch import PhotoJob, run_batch


class FaceDetectWorker(QThread):
    """Runs face detection for a list of PhotoItems that don't have one yet."""
    faceDetected = Signal(str, object)   # photo_id, FaceResult | None
    finishedAll = Signal()

    def __init__(self, photos, parent=None):
        super().__init__(parent)
        self._photos = photos

    def run(self):
        for photo in self._photos:
            try:
                result = detect_face(photo.image)
            except Exception:
                result = None
            self.faceDetected.emit(photo.id, result)
        self.finishedAll.emit()


class BatchWorker(QThread):
    """Wraps engine.batch.run_batch, forwarding per-job progress as a signal."""
    progress = Signal(int, int, str, str, str)   # done, total, photo_id, status, error
    finishedAll = Signal(list)

    def __init__(self, jobs: list[PhotoJob], id_by_path: dict, max_workers=None, parent=None):
        super().__init__(parent)
        self._jobs = jobs
        self._id_by_path = id_by_path
        self._max_workers = max_workers

    def run(self):
        def on_progress(done, total, job):
            photo_id = self._id_by_path.get(job.path, "")
            self.progress.emit(done, total, photo_id, job.status, job.error or "")

        result_jobs = run_batch(self._jobs, max_workers=self._max_workers, on_progress=on_progress)
        self.finishedAll.emit(result_jobs)
