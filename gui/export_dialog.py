"""
gui/export_dialog.py
----------------------
The "Process & Export" dialog: choose all-vs-selected photos, PDF paper
size when relevant, and per-photo copy counts.
"""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QListWidget, QListWidgetItem, QSpinBox, QCheckBox, QWidget, QDialogButtonBox,
)

from gui.widgets import bgr_to_qpixmap


class ExportDialog(QDialog):
    def __init__(self, photos, default_format: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Process & Export")
        self.setMinimumWidth(560)
        self.photos = photos
        self._row_widgets = {}  # photo_id -> (checkbox, spinbox|None)

        layout = QVBoxLayout(self)

        scope_row = QHBoxLayout()
        scope_row.addWidget(QLabel("Process:"))
        self.scope_combo = QComboBox()
        self.scope_combo.addItems(["All photos in batch", "Only selected below"])
        scope_row.addWidget(self.scope_combo, stretch=1)
        layout.addLayout(scope_row)

        self.pdf_row = QHBoxLayout()
        self.pdf_row.addWidget(QLabel("Paper size:"))
        self.paper_combo = QComboBox()
        self.paper_combo.addItems(["A4", "Letter", "4 × 6 in"])
        self.pdf_row.addWidget(self.paper_combo, stretch=1)
        pdf_wrap = QWidget()
        pdf_wrap.setLayout(self.pdf_row)
        layout.addWidget(pdf_wrap)
        pdf_wrap.setVisible(default_format == "pdf")
        self._pdf_wrap = pdf_wrap
        self._is_pdf = default_format == "pdf"

        layout.addWidget(QLabel("Include photos & copies:"))
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget, stretch=1)
        self._populate_list()

        buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        run_btn = buttons.addButton("Process & Export", QDialogButtonBox.AcceptRole)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)

    def _populate_list(self):
        self.list_widget.clear()
        self._row_widgets = {}
        for p in self.photos:
            item = QListWidgetItem()
            self.list_widget.addItem(item)
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(4, 2, 4, 2)

            check = QCheckBox()
            check.setChecked(True)
            row_layout.addWidget(check)

            thumb_label = QLabel()
            if p.thumb is not None:
                thumb_label.setPixmap(bgr_to_qpixmap(p.thumb).scaledToHeight(28, Qt.SmoothTransformation))
            row_layout.addWidget(thumb_label)

            name_label = QLabel(p.name)
            row_layout.addWidget(name_label, stretch=1)

            spin = None
            if self._is_pdf:
                spin = QSpinBox()
                spin.setRange(1, 99)
                spin.setValue(p.copies or 1)
                spin.setFixedWidth(56)
                row_layout.addWidget(spin)

            item.setSizeHint(row.sizeHint())
            self.list_widget.setItemWidget(item, row)
            self._row_widgets[p.id] = (check, spin)

    def result(self):
        """Returns (selected_ids_or_None, copies_by_id, paper_key)."""
        paper_map = {0: "a4", 1: "letter", 2: "4x6"}
        paper_key = paper_map.get(self.paper_combo.currentIndex(), "a4")

        copies_by_id = {}
        for photo_id, (check, spin) in self._row_widgets.items():
            copies_by_id[photo_id] = spin.value() if spin else 1

        if self.scope_combo.currentIndex() == 0:
            return None, copies_by_id, paper_key

        selected_ids = {pid for pid, (check, _) in self._row_widgets.items() if check.isChecked()}
        return selected_ids, copies_by_id, paper_key
