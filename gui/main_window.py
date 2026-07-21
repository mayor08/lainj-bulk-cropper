"""
gui/main_window.py
--------------------
The main application window: header, left filmstrip, center crop canvas,
right settings tabs, footer status bar, and the Export dialog.
"""

from __future__ import annotations
import os
import sys
from typing import Optional

import cv2
import numpy as np
from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QPixmap, QIcon, QColor
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QSplitter, QFileDialog, QTabWidget,
    QLineEdit, QComboBox, QCheckBox, QProgressBar, QMessageBox, QDialog,
    QScrollArea, QSpinBox, QDoubleSpinBox, QSizePolicy, QFrame,
)

from gui import theme
from gui.crop_view import CropView
from gui.widgets import LabeledSlider, ColorPickerButton, bgr_to_qimage, bgr_to_qpixmap
from gui.state import PhotoItem, make_photo_item, clone_settings, settings_for
from gui.workers import FaceDetectWorker, BatchWorker
from gui.export_dialog import ExportDialog

from engine.geometry import CropSpec, Margins, Rect, auto_crop_from_face, reflow_crop_to_ratio, clamp_crop_to_image
from engine.pipeline import PhotoSettings
from engine.batch import PhotoJob, output_filename, save_results
from engine.pdf_export import build_print_pdf, PdfTile

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lainj Bulk Photo Cropper — Crop Smarter. Finish Faster.")
        self.resize(1440, 900)
        self.setStyleSheet(theme.QSS)

        self.photos: list[PhotoItem] = []
        self.current_id: Optional[str] = None
        self.global_settings = PhotoSettings()
        self._suspend_panel_signals = False

        self._build_ui()
        self._wire_settings_panel()
        self.load_panel_from(None)
        self._show_stage_empty()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_center_panel())
        splitter.addWidget(self._build_right_panel())
        splitter.setSizes([300, 800, 340])
        root.addWidget(splitter, stretch=1)

        root.addWidget(self._build_footer())

    def _build_header(self) -> QWidget:
        bar = QWidget(objectName="HeaderBar")
        bar.setFixedHeight(58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 0, 18, 0)

        logo_label = QLabel()
        logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
        if os.path.exists(logo_path):
            pix = QPixmap(logo_path).scaled(36, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_label.setPixmap(pix)
        layout.addWidget(logo_label)

        brand_box = QVBoxLayout()
        brand_box.setSpacing(0)
        name_label = QLabel("Lainj Bulk Photo Cropper", objectName="BrandName")
        tag_label = QLabel("Crop Smarter. Finish Faster.", objectName="BrandTag")
        brand_box.addWidget(name_label)
        brand_box.addWidget(tag_label)
        layout.addLayout(brand_box)

        layout.addStretch(1)
        self.engine_status_label = QLabel("", objectName="Note")
        layout.addWidget(self.engine_status_label)

        export_btn = QPushButton("Export…", objectName="Primary")
        export_btn.clicked.connect(self.open_export_dialog)
        layout.addWidget(export_btn)
        return bar

    def _build_left_panel(self) -> QWidget:
        panel = QWidget(objectName="LeftPanel")
        panel.setMinimumWidth(260)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(QLabel("Source", objectName="PanelTitle"))
        source_row = QHBoxLayout()
        source_row.setContentsMargins(14, 0, 14, 10)
        btn_folder = QPushButton("Choose Folder")
        btn_files = QPushButton("Add Photos")
        btn_folder.clicked.connect(self.choose_source_folder)
        btn_files.clicked.connect(self.choose_source_files)
        source_row.addWidget(btn_folder)
        source_row.addWidget(btn_files)
        row_wrap = QWidget()
        row_wrap.setLayout(source_row)
        layout.addWidget(row_wrap)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(14, 6, 14, 0)
        self.batch_count_label = QLabel("Batch (0)", objectName="PanelTitle")
        clear_btn = QPushButton("Clear", objectName="Ghost")
        clear_btn.setMaximumWidth(60)
        clear_btn.clicked.connect(self.clear_all_photos)
        header_row.addWidget(self.batch_count_label)
        header_row.addStretch(1)
        header_row.addWidget(clear_btn)
        header_wrap = QWidget()
        header_wrap.setLayout(header_row)
        layout.addWidget(header_wrap)

        self.filmstrip = QListWidget()
        self.filmstrip.setIconSize(QSize(42, 42))
        self.filmstrip.itemClicked.connect(self._on_filmstrip_click)
        layout.addWidget(self.filmstrip, stretch=1)

        summary_row = QHBoxLayout()
        summary_row.setContentsMargins(14, 8, 14, 8)
        self.sum_ok_label = QLabel("Success: 0", objectName="Note")
        self.sum_fail_label = QLabel("Failed: 0", objectName="Note")
        self.sum_pending_label = QLabel("Pending: 0", objectName="Note")
        for lbl in (self.sum_ok_label, self.sum_fail_label, self.sum_pending_label):
            summary_row.addWidget(lbl)
        summary_wrap = QWidget()
        summary_wrap.setLayout(summary_row)
        layout.addWidget(summary_wrap)

        return panel

    def _build_center_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stage_empty_label = QLabel(
            "Load photos on the left, then select one\nto position its crop area.",
            objectName="Note"
        )
        self.stage_empty_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.stage_empty_label, stretch=1)

        self.crop_view = CropView()
        self.crop_view.cropChanged.connect(self._on_crop_box_dragged)
        self.crop_view.hide()
        layout.addWidget(self.crop_view, stretch=1)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(10, 8, 10, 8)
        btn_zoom_out = QPushButton("−", objectName="Ghost")
        btn_zoom_in = QPushButton("+", objectName="Ghost")
        btn_fit = QPushButton("Fit", objectName="Ghost")
        btn_detect = QPushButton("Detect Face", objectName="Ghost")
        btn_reset = QPushButton("Reset Crop", objectName="Ghost")
        for b, fn in (
            (btn_zoom_out, lambda: self.crop_view.scale(1 / 1.2, 1 / 1.2)),
            (btn_zoom_in, lambda: self.crop_view.scale(1.2, 1.2)),
            (btn_fit, self.crop_view.fit_to_view),
            (btn_detect, self.detect_face_for_current),
            (btn_reset, self.reset_crop_for_current),
        ):
            b.clicked.connect(fn)
            toolbar.addWidget(b)
        toolbar.addStretch(1)
        self.toolbar_wrap = QWidget()
        self.toolbar_wrap.setLayout(toolbar)
        layout.addWidget(self.toolbar_wrap)
        self.toolbar_wrap.hide()

        return panel

    def _build_right_panel(self) -> QWidget:
        panel = QWidget(objectName="RightPanel")
        panel.setMinimumWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_crop_tab(), "Crop")
        self.tabs.addTab(self._build_enhance_tab(), "Enhance")
        self.tabs.addTab(self._build_skin_makeup_tab(), "Skin & Makeup")
        self.tabs.addTab(self._build_id_tab(), "ID Photo")
        self.tabs.addTab(self._build_background_tab(), "Background")
        self.tabs.addTab(self._build_output_tab(), "Output")
        layout.addWidget(self.tabs, stretch=1)

        apply_row = QHBoxLayout()
        apply_row.setContentsMargins(14, 10, 14, 14)
        btn_apply_current = QPushButton("Apply to Current", objectName="Ghost")
        btn_apply_all = QPushButton("Apply to All", objectName="Primary")
        btn_apply_current.clicked.connect(self.apply_to_current)
        btn_apply_all.clicked.connect(self.apply_to_all)
        apply_row.addWidget(btn_apply_current)
        apply_row.addWidget(btn_apply_all)
        apply_wrap = QWidget()
        apply_wrap.setLayout(apply_row)
        layout.addWidget(apply_wrap)

        return panel

    def _scrollable(self, inner: QWidget) -> QScrollArea:
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setWidget(inner)
        return area

    def _section_title(self, text: str) -> QLabel:
        return QLabel(text, objectName="SectionTitle")

    # ------------------------------------------------------------------
    # Settings tabs
    # ------------------------------------------------------------------
    def _build_crop_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.addWidget(self._section_title("Crop size"))

        size_row = QHBoxLayout()
        self.crop_w_input = QDoubleSpinBox(); self.crop_w_input.setRange(0.1, 100); self.crop_w_input.setValue(3.5); self.crop_w_input.setSingleStep(0.1)
        self.crop_h_input = QDoubleSpinBox(); self.crop_h_input.setRange(0.1, 100); self.crop_h_input.setValue(4.5); self.crop_h_input.setSingleStep(0.1)
        size_row.addWidget(self._labeled(self.crop_w_input, "Width"))
        size_row.addWidget(self._labeled(self.crop_h_input, "Height"))
        v.addLayout(size_row)

        unit_row = QHBoxLayout()
        self.unit_combo = QComboBox(); self.unit_combo.addItems(["cm", "in"])
        self.dpi_combo = QComboBox(); self.dpi_combo.addItems(["150", "300", "600"]); self.dpi_combo.setCurrentText("300")
        unit_row.addWidget(self._labeled(self.unit_combo, "Unit"))
        unit_row.addWidget(self._labeled(self.dpi_combo, "Resolution (dpi)"))
        v.addLayout(unit_row)

        self.px_readout = QLabel("", objectName="Note")
        v.addWidget(self.px_readout)

        v.addWidget(self._section_title("Face margins (mm)"))
        self.margin_top = LabeledSlider("Top", 0, 40, 8, "mm")
        self.margin_bottom = LabeledSlider("Bottom", 0, 40, 10, "mm")
        self.margin_left = LabeledSlider("Left", 0, 40, 10, "mm")
        self.margin_right = LabeledSlider("Right", 0, 40, 10, "mm")
        for s in (self.margin_top, self.margin_bottom, self.margin_left, self.margin_right):
            v.addWidget(s)

        note = QLabel(
            "Margins are measured from the detected face edges to the crop "
            "border. Drag the crop box — or its corners — on the canvas to "
            "fine-tune manually; that overrides auto-placement for this photo.",
            objectName="Note")
        note.setWordWrap(True)
        v.addWidget(note)

        self.require_face_check = QCheckBox("Require a detected face")
        v.addWidget(self.require_face_check)
        v.addStretch(1)
        return self._scrollable(inner)

    def _build_enhance_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.addWidget(self._section_title("Light & color"))
        self.s_brightness = LabeledSlider("Brightness", -100, 100, 0)
        self.s_contrast = LabeledSlider("Contrast", -100, 100, 0)
        self.s_clarity = LabeledSlider("Clarity", 0, 100, 0)
        self.s_vibrance = LabeledSlider("Vibrance", -100, 100, 0)
        self.s_saturation = LabeledSlider("Saturation", -100, 100, 0)
        for s in (self.s_brightness, self.s_contrast, self.s_clarity, self.s_vibrance, self.s_saturation):
            v.addWidget(s)

        v.addWidget(self._section_title("Repair"))
        self.s_sharpen = LabeledSlider("Sharpen", 0, 100, 0)
        self.s_denoise = LabeledSlider("Denoise", 0, 100, 0)
        v.addWidget(self.s_sharpen)
        v.addWidget(self.s_denoise)
        note = QLabel("Denoise softens sensor noise/blur before sharpening is reapplied, so it won't just smear detail.", objectName="Note")
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch(1)
        return self._scrollable(inner)

    def _build_skin_makeup_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.addWidget(self._section_title("Skin"))
        self.s_skin = LabeledSlider("Blemish smoothing", 0, 100, 0)
        v.addWidget(self.s_skin)
        note = QLabel("Smooths tone within detected skin regions only — eyes, brows and hair stay sharp.", objectName="Note")
        note.setWordWrap(True)
        v.addWidget(note)

        v.addWidget(self._section_title("Makeup"))
        self.lip_check = QCheckBox("Lipstick")
        self.lip_color = ColorPickerButton((77, 56, 181))
        self.lip_intensity = LabeledSlider("Intensity", 0, 100, 45)
        v.addLayout(self._toggle_row(self.lip_check, self.lip_color))
        v.addWidget(self.lip_intensity)

        self.blush_check = QCheckBox("Blush")
        self.blush_color = ColorPickerButton((143, 118, 224))
        self.blush_intensity = LabeledSlider("Intensity", 0, 100, 30)
        v.addLayout(self._toggle_row(self.blush_check, self.blush_color))
        v.addWidget(self.blush_intensity)

        self.eye_check = QCheckBox("Eyeshadow")
        self.eye_color = ColorPickerButton((142, 92, 122))
        self.eye_intensity = LabeledSlider("Intensity", 0, 100, 30)
        v.addLayout(self._toggle_row(self.eye_check, self.eye_color))
        v.addWidget(self.eye_intensity)

        note2 = QLabel("Makeup placement uses detected facial landmarks (requires the optional face-mesh model — see README). Works best on front-facing portraits.", objectName="Note")
        note2.setWordWrap(True)
        v.addWidget(note2)
        v.addStretch(1)
        return self._scrollable(inner)

    def _build_id_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.addWidget(self._section_title("ID photo preset"))
        preset_row = QHBoxLayout()
        for label, w, h, unit in [
            ("2×2 in", 2, 2, "in"), ("3.5×4.5 cm", 3.5, 4.5, "cm"),
            ("5×5 cm", 5, 5, "cm"), ("Passport (2×2in)", 2, 2, "in"),
        ]:
            btn = QPushButton(label, objectName="Ghost")
            btn.clicked.connect(lambda _, w=w, h=h, u=unit: self._apply_size_preset(w, h, u))
            preset_row.addWidget(btn)
        v.addLayout(preset_row)

        self.id_clarity_check = QCheckBox("ID clarity finishing")
        v.addWidget(self.id_clarity_check)
        note = QLabel("Boosts sharpness, evens lighting and lifts local contrast so small printed photos stay crisp.", objectName="Note")
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch(1)
        return self._scrollable(inner)

    def _build_background_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)
        self.bg_check = QCheckBox("Remove background")
        v.addWidget(self.bg_check)

        self.bg_mode_combo = QComboBox()
        self.bg_mode_combo.addItems(["Transparent (PNG)", "Solid color"])
        v.addWidget(self._labeled(self.bg_mode_combo, "Replace with"))

        self.bg_color = ColorPickerButton((255, 255, 255))
        self.bg_feather = LabeledSlider("Edge softness", 0, 10, 2)
        bg_color_row = QHBoxLayout()
        bg_color_row.addWidget(self.bg_color)
        bg_color_row.addWidget(self.bg_feather, stretch=1)
        self.bg_color_wrap = QWidget()
        self.bg_color_wrap.setLayout(bg_color_row)
        v.addWidget(self.bg_color_wrap)
        self.bg_color_wrap.hide()

        note = QLabel(
            "Uses GrabCut by default (fully offline, no setup). For faster, "
            "cleaner edges on high-volume batches, install the optional "
            "MediaPipe segmentation model — see README.",
            objectName="Note")
        note.setWordWrap(True)
        v.addWidget(note)
        v.addStretch(1)
        return self._scrollable(inner)

    def _build_output_tab(self) -> QWidget:
        inner = QWidget()
        v = QVBoxLayout(inner)

        v.addWidget(self._section_title("Watermark"))
        self.wm_check = QCheckBox("Add watermark")
        v.addWidget(self.wm_check)
        self.wm_text = QLineEdit("PROOF")
        v.addWidget(self._labeled(self.wm_text, "Text"))
        wm_row = QHBoxLayout()
        self.wm_opacity = LabeledSlider("Opacity", 5, 100, 30, "%")
        self.wm_color = ColorPickerButton((255, 255, 255))
        wm_row.addWidget(self.wm_opacity, stretch=1)
        wm_row.addWidget(self.wm_color)
        v.addLayout(wm_row)
        self.wm_position_combo = QComboBox()
        self.wm_position_combo.addItems(["Centered, tiled", "Bottom right", "Bottom center", "Top left"])
        v.addWidget(self._labeled(self.wm_position_combo, "Position"))

        v.addWidget(self._section_title("File naming"))
        self.suffix_input = QLineEdit("_cropped")
        v.addWidget(self._labeled(self.suffix_input, "Suffix appended to filenames"))

        v.addWidget(self._section_title("Format"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(["JPG", "PNG", "Print-ready PDF"])
        v.addWidget(self._labeled(self.format_combo, "Output format"))
        self.quality_slider = LabeledSlider("JPG quality", 50, 100, 92)
        v.addWidget(self.quality_slider)

        v.addWidget(self._section_title("Destination"))
        out_folder_btn = QPushButton("Choose Output Folder")
        out_folder_btn.clicked.connect(self.choose_output_folder)
        v.addWidget(out_folder_btn)
        self.out_folder_hint = QLabel("No output folder chosen — files will be saved next to a folder you pick when exporting.", objectName="Note")
        self.out_folder_hint.setWordWrap(True)
        v.addWidget(self.out_folder_hint)
        v.addStretch(1)
        return self._scrollable(inner)

    def _labeled(self, widget: QWidget, label: str) -> QWidget:
        wrap = QWidget()
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 10)
        lay.setSpacing(4)
        lbl = QLabel(label, objectName="FieldLabel")
        lay.addWidget(lbl)
        lay.addWidget(widget)
        return wrap

    def _toggle_row(self, check: QCheckBox, color_btn: ColorPickerButton) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(check)
        row.addStretch(1)
        row.addWidget(color_btn)
        return row

    def _build_footer(self) -> QWidget:
        bar = QWidget(objectName="FooterBar")
        bar.setFixedHeight(30)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 0, 14, 0)
        self.footer_left_label = QLabel("Ready.", objectName="Note")
        layout.addWidget(self.footer_left_label)
        layout.addStretch(1)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(220)
        self.progress_bar.setTextVisible(False)
        self.progress_text = QLabel("0 / 0", objectName="Note")
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.progress_text)
        layout.addStretch(1)
        layout.addWidget(QLabel("Lainj Bulk Photo Cropper", objectName="Note"))
        return bar

    # ------------------------------------------------------------------
    # Settings panel <-> PhotoSettings binding
    # ------------------------------------------------------------------
    def _wire_settings_panel(self):
        widgets_that_trigger_sync = [
            self.crop_w_input, self.crop_h_input, self.unit_combo, self.dpi_combo,
            self.margin_top.slider, self.margin_bottom.slider, self.margin_left.slider, self.margin_right.slider,
            self.require_face_check,
            self.s_brightness.slider, self.s_contrast.slider, self.s_clarity.slider,
            self.s_vibrance.slider, self.s_saturation.slider, self.s_sharpen.slider, self.s_denoise.slider,
            self.s_skin.slider,
            self.lip_check, self.lip_intensity.slider,
            self.blush_check, self.blush_intensity.slider,
            self.eye_check, self.eye_intensity.slider,
            self.id_clarity_check,
            self.bg_check, self.bg_mode_combo, self.bg_feather.slider,
            self.wm_check, self.wm_text, self.wm_opacity.slider, self.wm_position_combo,
            self.suffix_input, self.format_combo, self.quality_slider.slider,
        ]
        for w in widgets_that_trigger_sync:
            if isinstance(w, QCheckBox):
                w.stateChanged.connect(self._on_panel_changed)
            elif isinstance(w, (QComboBox,)):
                w.currentIndexChanged.connect(self._on_panel_changed)
            elif isinstance(w, QLineEdit):
                w.textChanged.connect(self._on_panel_changed)
            else:  # sliders / spin boxes
                w.valueChanged.connect(self._on_panel_changed)
        self.lip_color.colorChanged.connect(lambda _: self._on_panel_changed())
        self.blush_color.colorChanged.connect(lambda _: self._on_panel_changed())
        self.eye_color.colorChanged.connect(lambda _: self._on_panel_changed())
        self.bg_color.colorChanged.connect(lambda _: self._on_panel_changed())
        self.wm_color.colorChanged.connect(lambda _: self._on_panel_changed())
        self.bg_mode_combo.currentIndexChanged.connect(self._on_bg_mode_changed)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)

    def _on_bg_mode_changed(self):
        self.bg_color_wrap.setVisible(self.bg_mode_combo.currentIndex() == 1)

    def _on_format_changed(self):
        is_jpg = self.format_combo.currentIndex() == 0
        self.quality_slider.setVisible(is_jpg)

    def load_panel_from(self, photo: Optional[PhotoItem]):
        """Push a PhotoSettings (global, or a photo's override) into every widget."""
        s = settings_for(photo, self.global_settings)
        self._suspend_panel_signals = True
        try:
            self.crop_w_input.setValue(s.crop.width)
            self.crop_h_input.setValue(s.crop.height)
            self.unit_combo.setCurrentText(s.crop.unit)
            self.dpi_combo.setCurrentText(str(s.crop.dpi))
            self.margin_top.setValue(int(s.crop.margins.top))
            self.margin_bottom.setValue(int(s.crop.margins.bottom))
            self.margin_left.setValue(int(s.crop.margins.left))
            self.margin_right.setValue(int(s.crop.margins.right))
            self.require_face_check.setChecked(s.require_face)

            self.s_brightness.setValue(int(s.enhance.brightness))
            self.s_contrast.setValue(int(s.enhance.contrast))
            self.s_clarity.setValue(int(s.enhance.clarity))
            self.s_vibrance.setValue(int(s.enhance.vibrance))
            self.s_saturation.setValue(int(s.enhance.saturation))
            self.s_sharpen.setValue(int(s.enhance.sharpen))
            self.s_denoise.setValue(int(s.enhance.denoise))

            self.s_skin.setValue(int(s.skin_smooth))
            self.lip_check.setChecked(s.makeup.lipstick["on"])
            self.lip_intensity.setValue(int(s.makeup.lipstick["intensity"]))
            self.blush_check.setChecked(s.makeup.blush["on"])
            self.blush_intensity.setValue(int(s.makeup.blush["intensity"]))
            self.eye_check.setChecked(s.makeup.eyeshadow["on"])
            self.eye_intensity.setValue(int(s.makeup.eyeshadow["intensity"]))

            self.id_clarity_check.setChecked(s.id_clarity)

            self.bg_check.setChecked(s.background.on)
            self.bg_mode_combo.setCurrentIndex(0 if s.background.mode == "transparent" else 1)
            self.bg_feather.setValue(int(s.background.feather))
            self.bg_color_wrap.setVisible(s.background.mode == "color")

            self.wm_check.setChecked(s.watermark.on)
            self.wm_text.setText(s.watermark.text)
            self.wm_opacity.setValue(int(s.watermark.opacity))

            self.suffix_input.setText(s.output.suffix)
            fmt_index = {"jpg": 0, "png": 1, "pdf": 2}.get(s.output.format, 0)
            self.format_combo.setCurrentIndex(fmt_index)
            self.quality_slider.setValue(int(s.output.quality))
            self.quality_slider.setVisible(s.output.format == "jpg")
        finally:
            self._suspend_panel_signals = False
        self._refresh_px_readout()

    def read_panel_into(self, s: PhotoSettings):
        s.crop.width = self.crop_w_input.value()
        s.crop.height = self.crop_h_input.value()
        s.crop.unit = self.unit_combo.currentText()
        s.crop.dpi = int(self.dpi_combo.currentText())
        s.crop.margins.top = self.margin_top.value()
        s.crop.margins.bottom = self.margin_bottom.value()
        s.crop.margins.left = self.margin_left.value()
        s.crop.margins.right = self.margin_right.value()
        s.require_face = self.require_face_check.isChecked()

        s.enhance.brightness = self.s_brightness.value()
        s.enhance.contrast = self.s_contrast.value()
        s.enhance.clarity = self.s_clarity.value()
        s.enhance.vibrance = self.s_vibrance.value()
        s.enhance.saturation = self.s_saturation.value()
        s.enhance.sharpen = self.s_sharpen.value()
        s.enhance.denoise = self.s_denoise.value()

        s.skin_smooth = self.s_skin.value()
        s.makeup.lipstick = {"on": self.lip_check.isChecked(), "color_bgr": self.lip_color.bgr(), "intensity": self.lip_intensity.value()}
        s.makeup.blush = {"on": self.blush_check.isChecked(), "color_bgr": self.blush_color.bgr(), "intensity": self.blush_intensity.value()}
        s.makeup.eyeshadow = {"on": self.eye_check.isChecked(), "color_bgr": self.eye_color.bgr(), "intensity": self.eye_intensity.value()}

        s.id_clarity = self.id_clarity_check.isChecked()

        s.background.on = self.bg_check.isChecked()
        s.background.mode = "transparent" if self.bg_mode_combo.currentIndex() == 0 else "color"
        s.background.color_bgr = self.bg_color.bgr()
        s.background.feather = self.bg_feather.value()

        s.watermark.on = self.wm_check.isChecked()
        s.watermark.text = self.wm_text.text()
        s.watermark.opacity = self.wm_opacity.value()
        s.watermark.color_bgr = self.wm_color.bgr()
        pos_map = {0: "center", 1: "bottom-right", 2: "bottom-center", 3: "top-left"}
        s.watermark.position = pos_map.get(self.wm_position_combo.currentIndex(), "center")

        s.output.suffix = self.suffix_input.text()
        fmt_map = {0: "jpg", 1: "png", 2: "pdf"}
        s.output.format = fmt_map.get(self.format_combo.currentIndex(), "jpg")
        s.output.quality = self.quality_slider.value()

    def _refresh_px_readout(self):
        try:
            w = self.crop_w_input.value(); h = self.crop_h_input.value()
            dpi = int(self.dpi_combo.currentText()); unit = self.unit_combo.currentText()
            spec = CropSpec(width=w, height=h, unit=unit, dpi=dpi)
            out_w, out_h = spec.output_size_px()
            self.px_readout.setText(f"Output: {out_w} × {out_h} px at {dpi} dpi")
        except Exception:
            pass

    def _on_panel_changed(self, *args):
        if self._suspend_panel_signals:
            return
        photo = self.current_photo()
        target = photo.overrides if (photo and photo.overrides is not None) else self.global_settings
        self.read_panel_into(target)
        self._refresh_px_readout()
        self._on_bg_mode_changed()
        self._on_format_changed()
        if photo and photo.overrides is None:
            self._recompute_crop_for_photo(photo)
            self._render_stage()
        elif photo:
            self._recompute_crop_for_photo(photo)
            self._render_stage()

    def _apply_size_preset(self, w, h, unit):
        self._suspend_panel_signals = True
        self.crop_w_input.setValue(w)
        self.crop_h_input.setValue(h)
        self.unit_combo.setCurrentText(unit)
        self._suspend_panel_signals = False
        self.id_clarity_check.setChecked(True)
        self._on_panel_changed()

    # ------------------------------------------------------------------
    # Loading photos
    # ------------------------------------------------------------------
    def choose_source_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose source folder")
        if not folder:
            return
        paths = [os.path.join(folder, f) for f in sorted(os.listdir(folder))
                  if f.lower().endswith(IMAGE_EXTS)]
        self._load_paths(paths)

    def choose_source_files(self):
        filt = "Images (*.jpg *.jpeg *.png *.bmp *.webp)"
        paths, _ = QFileDialog.getOpenFileNames(self, "Add photos", "", filt)
        self._load_paths(paths)

    def _load_paths(self, paths: list[str]):
        if not paths:
            return
        loaded = 0
        for path in paths:
            data = np.fromfile(path, dtype=np.uint8)
            img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            if img is None:
                continue
            self.photos.append(make_photo_item(path, img))
            loaded += 1
        if loaded == 0:
            QMessageBox.warning(self, "No images loaded", "None of the selected files could be read as images.")
            return
        self._render_filmstrip()
        if self.current_id is None and self.photos:
            self.select_photo(self.photos[0].id)
        self.statusBar_message(f"Loaded {loaded} photo(s).")
        self._start_face_detection(self.photos)

    def clear_all_photos(self):
        if not self.photos:
            return
        if QMessageBox.question(self, "Clear batch", "Remove all photos from the batch?") != QMessageBox.Yes:
            return
        self.photos.clear()
        self.current_id = None
        self._render_filmstrip()
        self._show_stage_empty()

    def _start_face_detection(self, photos: list[PhotoItem]):
        targets = [p for p in photos if p.face is None]
        if not targets:
            return
        self.engine_status_label.setText("Detecting faces…")
        self._face_worker = FaceDetectWorker(targets)
        self._face_worker.faceDetected.connect(self._on_face_detected)
        self._face_worker.finishedAll.connect(lambda: self.engine_status_label.setText(""))
        self._face_worker.start()

    def _on_face_detected(self, photo_id: str, face_result):
        photo = self._find_photo(photo_id)
        if not photo:
            return
        photo.face = face_result
        if not photo.crop_is_manual:
            self._recompute_crop_for_photo(photo)
        self._render_filmstrip()
        if photo_id == self.current_id:
            self._render_stage()

    # ------------------------------------------------------------------
    # Filmstrip
    # ------------------------------------------------------------------
    def _find_photo(self, photo_id) -> Optional[PhotoItem]:
        for p in self.photos:
            if p.id == photo_id:
                return p
        return None

    def current_photo(self) -> Optional[PhotoItem]:
        return self._find_photo(self.current_id) if self.current_id else None

    def _render_filmstrip(self):
        self.filmstrip.clear()
        for p in self.photos:
            label = f"{p.name}\n{p.width}×{p.height}"
            if p.overrides:
                label += " · custom"
            if not p.face:
                label += " · no face"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, p.id)
            if p.thumb is not None:
                item.setIcon(QIcon(bgr_to_qpixmap(p.thumb)))
            color = {"pending": theme.TEXT_2, "processing": theme.TEAL,
                     "done": theme.OK, "error": theme.DANGER}[p.status]
            item.setForeground(QColor(theme.TEXT_0))
            item.setToolTip(p.error if p.status == "error" and p.error else p.status.title())
            self.filmstrip.addItem(item)
            if p.id == self.current_id:
                item.setSelected(True)
        self.batch_count_label.setText(f"Batch ({len(self.photos)})")
        ok = sum(1 for p in self.photos if p.status == "done")
        fail = sum(1 for p in self.photos if p.status == "error")
        pending = len(self.photos) - ok - fail
        self.sum_ok_label.setText(f"Success: {ok}")
        self.sum_fail_label.setText(f"Failed: {fail}")
        self.sum_pending_label.setText(f"Pending: {pending}")

    def _on_filmstrip_click(self, item: QListWidgetItem):
        photo_id = item.data(Qt.UserRole)
        self.select_photo(photo_id)

    def select_photo(self, photo_id: str):
        self.current_id = photo_id
        self._render_filmstrip()
        photo = self.current_photo()
        self.load_panel_from(photo)
        self._render_stage()

    # ------------------------------------------------------------------
    # Stage (crop canvas)
    # ------------------------------------------------------------------
    def _show_stage_empty(self):
        self.stage_empty_label.show()
        self.crop_view.hide()
        self.toolbar_wrap.hide()

    def _recompute_crop_for_photo(self, photo: PhotoItem):
        s = settings_for(photo, self.global_settings)
        face_box = photo.face.box if photo.face else None
        photo.crop = auto_crop_from_face(face_box, photo.width, photo.height, s.crop)

    def _render_stage(self):
        photo = self.current_photo()
        if not photo:
            self._show_stage_empty()
            return
        self.stage_empty_label.hide()
        self.crop_view.show()
        self.toolbar_wrap.show()

        qimg = bgr_to_qimage(photo.image)
        self.crop_view.set_image(qimg)

        if photo.crop is None:
            self._recompute_crop_for_photo(photo)

        s = settings_for(photo, self.global_settings)
        ratio = s.crop.ratio()

        if photo.face:
            fb = photo.face.box
            self.crop_view.show_face_box(fb.x, fb.y, fb.w, fb.h)
        else:
            self.crop_view.show_face_box(0, 0, 0, 0)

        c = photo.crop
        self.crop_view.set_crop(c.x, c.y, c.w, c.h, ratio)
        self.crop_view.fit_to_view()

    def _on_crop_box_dragged(self, x, y, w, h):
        photo = self.current_photo()
        if not photo:
            return
        photo.crop = clamp_crop_to_image(Rect(x, y, w, h), photo.width, photo.height)
        photo.crop_is_manual = True
        self._render_filmstrip()

    def detect_face_for_current(self):
        photo = self.current_photo()
        if not photo:
            return
        from engine.detection import detect_face
        photo.face = detect_face(photo.image)
        if photo.face is None:
            QMessageBox.information(self, "No face found", "No face was detected in this photo.")
        photo.crop_is_manual = False
        self._recompute_crop_for_photo(photo)
        self._render_stage()
        self._render_filmstrip()

    def reset_crop_for_current(self):
        photo = self.current_photo()
        if not photo:
            return
        photo.crop_is_manual = False
        self._recompute_crop_for_photo(photo)
        self._render_stage()
        self._render_filmstrip()

    def statusBar_message(self, text: str):
        self.footer_left_label.setText(text)

    # ------------------------------------------------------------------
    # Apply to Current / Apply to All
    # ------------------------------------------------------------------
    def apply_to_current(self):
        photo = self.current_photo()
        if not photo:
            QMessageBox.information(self, "No photo selected", "Select a photo first.")
            return
        photo.overrides = clone_settings(self.global_settings)
        if not photo.crop_is_manual:
            self._recompute_crop_for_photo(photo)
        self._render_filmstrip()
        self.statusBar_message(f'Custom settings saved for "{photo.name}".')

    def apply_to_all(self):
        if not self.photos:
            QMessageBox.information(self, "No photos", "No photos loaded.")
            return
        for photo in self.photos:
            photo.overrides = None
            if not photo.crop_is_manual:
                self._recompute_crop_for_photo(photo)
        self._render_filmstrip()
        self._render_stage()
        self.statusBar_message("Global settings applied to all photos.")

    # ------------------------------------------------------------------
    # Output folder + export
    # ------------------------------------------------------------------
    def choose_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Choose output folder")
        if not folder:
            return
        self.output_dir = folder
        self.out_folder_hint.setText(f"Output folder set: {folder}")

    def open_export_dialog(self):
        if not self.photos:
            QMessageBox.information(self, "No photos", "Load some photos first.")
            return
        dlg = ExportDialog(self.photos, self.global_settings.output.format, self)
        if dlg.exec() != QDialog.Accepted:
            return
        selected_ids, copies_by_id, paper_key = dlg.result()
        targets = [p for p in self.photos if p.id in selected_ids] if selected_ids is not None else list(self.photos)
        for p in targets:
            p.copies = copies_by_id.get(p.id, 1)
        self._run_export(targets, paper_key)

    def _run_export(self, targets: list[PhotoItem], paper_key: str):
        if not hasattr(self, "output_dir"):
            folder = QFileDialog.getExistingDirectory(self, "Choose a folder to save processed photos")
            if not folder:
                return
            self.output_dir = folder
            self.out_folder_hint.setText(f"Output folder set: {folder}")

        jobs = []
        id_by_path = {}
        for p in targets:
            s = settings_for(p, self.global_settings)
            manual_crop = p.crop if p.crop_is_manual else None
            job = PhotoJob(path=p.path, name=p.name, settings=s, manual_crop=manual_crop)
            jobs.append(job)
            id_by_path[p.path] = p.id

        self.progress_bar.setMaximum(len(jobs))
        self.progress_bar.setValue(0)
        self.progress_text.setText(f"0 / {len(jobs)}")
        self.statusBar_message("Processing batch…")

        self._batch_worker = BatchWorker(jobs, id_by_path)
        self._batch_worker.progress.connect(self._on_batch_progress)
        self._batch_worker.finishedAll.connect(lambda result_jobs: self._on_batch_finished(result_jobs, paper_key))
        self._batch_worker.start()

    def _on_batch_progress(self, done, total, photo_id, status, error):
        photo = self._find_photo(photo_id)
        if photo:
            photo.status = status
            photo.error = error or None
        self._render_filmstrip()
        self.progress_bar.setValue(done)
        self.progress_text.setText(f"{done} / {total}")

    def _on_batch_finished(self, result_jobs: list[PhotoJob], paper_key: str):
        by_path = {j.path: j for j in result_jobs}
        for p in self.photos:
            job = by_path.get(p.path)
            if job is None:
                continue
            p.status = job.status
            p.error = job.error
            p.result = job.result
            p.output_format_used = job.output_format_used
        self._render_filmstrip()

        ok_jobs = [j for j in result_jobs if j.status == "done"]
        fail_jobs = [j for j in result_jobs if j.status == "error"]
        self.statusBar_message(f"Done: {len(ok_jobs)} succeeded, {len(fail_jobs)} failed.")

        if not ok_jobs:
            QMessageBox.warning(self, "Nothing to export", "No photos processed successfully.")
            return

        wants_pdf = any(j.output_format_used == "pdf" for j in ok_jobs)
        if wants_pdf:
            self._export_pdf(ok_jobs, paper_key)
        else:
            written = save_results(ok_jobs, self.output_dir)
            QMessageBox.information(self, "Export complete",
                                     f"Saved {len(written)} photo(s) to:\n{self.output_dir}")

    def _export_pdf(self, ok_jobs: list[PhotoJob], paper_key: str):
        tiles = []
        by_path = {p.path: p for p in self.photos}
        for job in ok_jobs:
            photo = by_path.get(job.path)
            copies = photo.copies if photo else 1
            s = job.settings
            tiles.append(PdfTile(image_bgr=job.result, width=s.crop.width, height=s.crop.height,
                                  unit=s.crop.unit, copies=copies))
        try:
            pdf_bytes = build_print_pdf(tiles, paper_key)
        except Exception as e:
            QMessageBox.critical(self, "PDF export failed", str(e))
            return
        out_path = os.path.join(self.output_dir, "Lainj_Print_Ready.pdf")
        with open(out_path, "wb") as f:
            f.write(pdf_bytes)
        QMessageBox.information(self, "PDF ready", f"Print-ready PDF saved to:\n{out_path}")
