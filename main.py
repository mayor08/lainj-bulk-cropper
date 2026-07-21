"""
main.py
--------
Entry point for Lainj Bulk Photo Cropper. Run with:  python main.py
Or build a standalone .exe with PyInstaller — see build/README_BUILD.md.
"""

import sys
import os

# Make sure "engine" and "gui" are importable as top-level packages
# regardless of the working directory this is launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Lainj Bulk Photo Cropper")
    app.setOrganizationName("Lainj")

    icon_path = os.path.join(os.path.dirname(__file__), "assets", "logo.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
