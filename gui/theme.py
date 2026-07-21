"""
gui/theme.py
------------
Deep-grey Qt stylesheet (QSS) shared by the whole app, plus the palette
as plain constants for anywhere Qt code needs raw colors (e.g. drawing
the crop overlay in a QGraphicsView).
"""

BG_0 = "#111214"
BG_1 = "#18191c"
BG_2 = "#202226"
BG_3 = "#2a2c31"
BG_4 = "#35373d"
LINE = "#333539"
TEXT_0 = "#eceae6"
TEXT_1 = "#b7b5b0"
TEXT_2 = "#83807a"
BRASS = "#c9a24c"
BRASS_HI = "#e0bb63"
BRASS_DIM = "#8a713a"
TEAL = "#4fb3a9"
DANGER = "#d1685a"
OK = "#5cb87a"

QSS = f"""
QWidget {{
    background-color: {BG_0};
    color: {TEXT_0};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}

QMainWindow, #LeftPanel, #RightPanel, #HeaderBar, #FooterBar {{
    background-color: {BG_1};
}}

QLabel#BrandName {{
    font-size: 16px; font-weight: 700; color: {TEXT_0};
}}
QLabel#BrandTag {{
    font-size: 11px; color: {BRASS}; font-weight: 500;
}}
QLabel#SectionTitle {{
    font-size: 11px; font-weight: 700; color: {TEXT_2};
    letter-spacing: 1px; text-transform: uppercase;
    padding-top: 10px;
}}
QLabel#PanelTitle {{
    font-size: 11px; font-weight: 600; color: {TEXT_2};
    padding: 6px 2px;
}}
QLabel#FieldLabel {{ font-size: 12px; color: {TEXT_1}; }}
QLabel#ValueReadout {{ font-size: 11px; color: {BRASS_HI}; font-family: Consolas, monospace; }}
QLabel#Note {{ font-size: 11px; color: {TEXT_2}; }}

QPushButton {{
    background-color: {BG_3};
    border: 1px solid {BG_4};
    border-radius: 3px;
    padding: 7px 13px;
    font-size: 12.5px;
    font-weight: 500;
}}
QPushButton:hover {{ background-color: #33353b; border-color: #45474e; }}
QPushButton:pressed {{ background-color: #2a2c31; }}
QPushButton:disabled {{ color: {TEXT_2}; }}
QPushButton#Primary {{
    background-color: {BRASS}; border-color: {BRASS}; color: #1b1608; font-weight: 700;
}}
QPushButton#Primary:hover {{ background-color: {BRASS_HI}; border-color: {BRASS_HI}; }}
QPushButton#Ghost {{ background-color: transparent; border-color: {LINE}; }}
QPushButton#Ghost:hover {{ background-color: {BG_2}; }}

QTabWidget::pane {{ border: 1px solid {LINE}; background-color: {BG_0}; top: -1px; }}
QTabBar::tab {{
    background-color: transparent; color: {TEXT_2};
    padding: 8px 14px; font-size: 12px; font-weight: 600;
    border: 1px solid transparent; border-bottom: none;
}}
QTabBar::tab:selected {{ color: {BRASS_HI}; background-color: {BG_0}; border-color: {LINE}; }}
QTabBar::tab:hover {{ color: {TEXT_0}; }}

QListWidget {{
    background-color: {BG_1}; border: none; outline: none;
}}
QListWidget::item {{
    background-color: {BG_2}; border-radius: 3px; margin: 3px 8px; padding: 6px;
}}
QListWidget::item:selected {{
    background-color: #26221a; border: 1px solid {BRASS};
}}
QListWidget::item:hover:!selected {{ background-color: {BG_3}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {BG_2}; border: 1px solid {BG_4}; border-radius: 3px;
    padding: 6px 8px; color: {TEXT_0};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background-color: {BG_2}; color: {TEXT_0}; selection-background-color: {BRASS_DIM};
}}

QSlider::groove:horizontal {{
    height: 3px; background: {BG_4}; border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {BRASS_HI}; border: 2px solid #1b1608; width: 12px; height: 12px;
    margin: -5px 0; border-radius: 8px;
}}
QSlider::sub-page:horizontal {{ background: {BRASS_DIM}; border-radius: 2px; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 34px; height: 18px; border-radius: 9px; background: {BG_4};
}}
QCheckBox::indicator:checked {{ background: {BRASS_DIM}; }}

QProgressBar {{
    background-color: {BG_3}; border: none; border-radius: 2px; height: 6px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{ background-color: {BRASS}; border-radius: 2px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BG_4}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: #45474e; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

QSplitter::handle {{ background-color: {LINE}; }}

#StatusDotPending {{ background-color: {TEXT_2}; border-radius: 5px; }}
#StatusDotProcessing {{ background-color: {TEAL}; border-radius: 5px; }}
#StatusDotDone {{ background-color: {OK}; border-radius: 5px; }}
#StatusDotError {{ background-color: {DANGER}; border-radius: 5px; }}
"""
