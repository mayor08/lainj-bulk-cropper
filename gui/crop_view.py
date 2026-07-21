"""
gui/crop_view.py
------------------
A QGraphicsView that shows the current photo and an interactive crop
rectangle: draggable body, draggable corner handles (aspect-ratio locked),
and an optional dashed box showing the detected face for reference.
"""

from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, Signal, QPointF
from PySide6.QtGui import QPixmap, QPen, QColor, QBrush, QImage
from PySide6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsRectItem,
    QGraphicsItem,
)

from gui import theme

HANDLE_SIZE = 10


class _Handle(QGraphicsRectItem):
    def __init__(self, corner: str, parent_box: "CropBoxItem"):
        super().__init__(-HANDLE_SIZE / 2, -HANDLE_SIZE / 2, HANDLE_SIZE, HANDLE_SIZE)
        self.corner = corner
        self.parent_box = parent_box
        self.setBrush(QBrush(QColor(theme.BRASS_HI)))
        self.setPen(QPen(QColor("#1b1608"), 1.5))
        self.setFlag(QGraphicsItem.ItemIsMovable, False)
        self.setZValue(10)
        cursors = {
            "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor,
            "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
        }
        self.setCursor(cursors[corner])
        self.setAcceptedMouseButtons(Qt.LeftButton)

    def mousePressEvent(self, event):
        self.parent_box.begin_resize(self.corner, event.scenePos())
        event.accept()

    def mouseMoveEvent(self, event):
        self.parent_box.update_resize(event.scenePos())
        event.accept()

    def mouseReleaseEvent(self, event):
        self.parent_box.end_resize()
        event.accept()


class CropBoxItem(QGraphicsRectItem):
    """A movable, resizable rectangle that keeps a fixed aspect ratio while
    resizing. Reports every change back to the owning CropView via
    on_changed(rect_in_image_coords)."""

    def __init__(self, rect: QRectF, ratio: float, image_bounds: QRectF, on_changed):
        super().__init__(rect)
        self.ratio = ratio
        self.image_bounds = image_bounds
        self.on_changed = on_changed
        self.setPen(QPen(QColor(theme.BRASS_HI), 2))
        self.setBrush(QBrush(Qt.NoBrush))
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsScenePositionChanges, True)
        self.setCursor(Qt.SizeAllCursor)
        self.setZValue(5)

        self._handles = {c: _Handle(c, self) for c in ("tl", "tr", "bl", "br")}
        for h in self._handles.values():
            h.setParentItem(self)
        self._layout_handles()

        self._resize_corner = None
        self._resize_start_scene = None
        self._resize_start_rect = None

    def _layout_handles(self):
        r = self.rect()
        pos = {"tl": r.topLeft(), "tr": r.topRight(), "bl": r.bottomLeft(), "br": r.bottomRight()}
        for corner, handle in self._handles.items():
            handle.setPos(pos[corner])

    def set_ratio(self, ratio: float):
        self.ratio = ratio
        r = self.rect()
        cx, cy = r.center().x(), r.center().y()
        w, h = r.width(), r.height()
        if w / h > ratio:
            w = h * ratio
        else:
            h = w / ratio
        self._set_clamped_rect(QRectF(cx - w / 2, cy - h / 2, w, h))

    def _set_clamped_rect(self, rect: QRectF):
        b = self.image_bounds
        w = min(rect.width(), b.width())
        h = min(rect.height(), b.height())
        # keep ratio while shrinking to fit
        if w / h > self.ratio:
            w = h * self.ratio
        else:
            h = w / self.ratio
        x = max(b.left(), min(rect.left(), b.right() - w))
        y = max(b.top(), min(rect.top(), b.bottom() - h))
        self.setRect(QRectF(x, y, w, h))
        self._layout_handles()
        if self.on_changed:
            self.on_changed(self.rect())

    def mouseMoveEvent(self, event):
        delta = event.scenePos() - event.lastScenePos()
        r = self.rect().translated(delta)
        self._set_clamped_rect(r)
        event.accept()

    def begin_resize(self, corner, scene_pos):
        self._resize_corner = corner
        self._resize_start_scene = scene_pos
        self._resize_start_rect = QRectF(self.rect())

    def update_resize(self, scene_pos: QPointF):
        if not self._resize_corner:
            return
        dx = scene_pos.x() - self._resize_start_scene.x()
        start = self._resize_start_rect
        anchor_right = "l" in self._resize_corner
        anchor_bottom = "t" in self._resize_corner
        anchor_x = start.right() if anchor_right else start.left()
        anchor_y = start.bottom() if anchor_bottom else start.top()
        raw_w = (start.right() - (start.left() + dx)) if anchor_right else (start.width() + dx)
        new_w = max(24.0, raw_w)
        new_h = new_w / self.ratio
        x = anchor_x - new_w if anchor_right else anchor_x
        y = anchor_y - new_h if anchor_bottom else anchor_y
        self._set_clamped_rect(QRectF(x, y, new_w, new_h))

    def end_resize(self):
        self._resize_corner = None


class CropView(QGraphicsView):
    cropChanged = Signal(float, float, float, float)  # x, y, w, h in image pixel coords

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(self.renderHints())
        self.setBackgroundBrush(QBrush(QColor(theme.BG_0)))
        self.setDragMode(QGraphicsView.NoDrag)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self._pixmap_item: QGraphicsPixmapItem | None = None
        self._crop_item: CropBoxItem | None = None
        self._face_item: QGraphicsRectItem | None = None
        self._image_w = 0
        self._image_h = 0
        self._suspend_signal = False

    def set_image(self, qimage: QImage):
        self.scene().clear()
        self._crop_item = None
        self._face_item = None
        pix = QPixmap.fromImage(qimage)
        self._pixmap_item = self.scene().addPixmap(pix)
        self._image_w, self._image_h = qimage.width(), qimage.height()
        self.scene().setSceneRect(0, 0, self._image_w, self._image_h)

    def show_face_box(self, x, y, w, h):
        if self._face_item:
            self.scene().removeItem(self._face_item)
            self._face_item = None
        if w <= 0 or h <= 0:
            return
        pen = QPen(QColor(theme.TEAL))
        pen.setStyle(Qt.DashLine)
        pen.setWidth(1)
        self._face_item = self.scene().addRect(QRectF(x, y, w, h), pen)
        self._face_item.setZValue(3)

    def set_crop(self, x, y, w, h, ratio):
        bounds = QRectF(0, 0, self._image_w, self._image_h)
        if self._crop_item is None:
            self._crop_item = CropBoxItem(QRectF(x, y, w, h), ratio, bounds, self._on_box_changed)
            self.scene().addItem(self._crop_item)
        else:
            self._suspend_signal = True
            self._crop_item.ratio = ratio
            self._crop_item._set_clamped_rect(QRectF(x, y, w, h))
            self._suspend_signal = False

    def set_ratio_only(self, ratio: float):
        if self._crop_item:
            self._crop_item.set_ratio(ratio)

    def _on_box_changed(self, rect: QRectF):
        if self._suspend_signal:
            return
        self.cropChanged.emit(rect.x(), rect.y(), rect.width(), rect.height())

    def fit_to_view(self):
        if self._pixmap_item:
            self.fitInView(self._pixmap_item, Qt.KeepAspectRatio)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)
