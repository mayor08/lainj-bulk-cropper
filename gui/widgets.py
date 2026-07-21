"""
gui/widgets.py
---------------
Small reusable UI pieces: a slider with an inline value readout, and the
numpy<->QImage/QPixmap conversion helpers used throughout the GUI layer.
"""

from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QSlider, QColorDialog, QPushButton


def bgr_to_qimage(img: np.ndarray) -> QImage:
    """Accepts BGR (3-channel) or BGRA (4-channel) uint8 numpy arrays."""
    img = np.ascontiguousarray(img)
    h, w = img.shape[:2]
    if img.shape[2] == 4:
        rgba = img[..., [2, 1, 0, 3]].copy()
        qimg = QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888)
    else:
        rgb = img[..., ::-1].copy()
        qimg = QImage(rgb.data, w, h, w * 3, QImage.Format_RGB888)
    return qimg.copy()  # detach from the numpy buffer's lifetime


def bgr_to_qpixmap(img: np.ndarray) -> QPixmap:
    return QPixmap.fromImage(bgr_to_qimage(img))


class LabeledSlider(QWidget):
    """A QLabel(name) + value readout above a QSlider. Emits valueChanged(int)."""
    valueChanged = Signal(int)

    def __init__(self, label: str, minimum: int, maximum: int, value: int = 0,
                 suffix: str = "", parent=None):
        super().__init__(parent)
        self._suffix = suffix
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 10)
        outer.setSpacing(4)

        row = QHBoxLayout()
        self.name_label = QLabel(label)
        self.name_label.setObjectName("FieldLabel")
        self.value_label = QLabel(f"{value}{suffix}")
        self.value_label.setObjectName("ValueReadout")
        row.addWidget(self.name_label)
        row.addStretch(1)
        row.addWidget(self.value_label)
        outer.addLayout(row)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(minimum)
        self.slider.setMaximum(maximum)
        self.slider.setValue(value)
        self.slider.valueChanged.connect(self._on_change)
        outer.addWidget(self.slider)

    def _on_change(self, v):
        self.value_label.setText(f"{v}{self._suffix}")
        self.valueChanged.emit(v)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int):
        self.slider.setValue(v)


class ColorPickerButton(QPushButton):
    """A small round swatch button that opens a QColorDialog and emits
    colorChanged(bgr_tuple) on selection."""
    colorChanged = Signal(tuple)

    def __init__(self, initial_bgr=(255, 255, 255), parent=None):
        super().__init__(parent)
        self.setFixedSize(28, 28)
        self._bgr = initial_bgr
        self._apply_style()
        self.clicked.connect(self._pick)

    def _apply_style(self):
        b, g, r = self._bgr
        self.setStyleSheet(
            f"QPushButton {{ background-color: rgb({r},{g},{b}); border-radius: 14px; "
            f"border: 1px solid #35373d; }}"
        )

    def _pick(self):
        from PySide6.QtGui import QColor
        b, g, r = self._bgr
        color = QColorDialog.getColor(QColor(r, g, b), self)
        if color.isValid():
            self._bgr = (color.blue(), color.green(), color.red())
            self._apply_style()
            self.colorChanged.emit(self._bgr)

    def bgr(self):
        return self._bgr
