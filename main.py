from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from brightness_control import theme
from brightness_control.main_window import MainWindow


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("Brightness Control")
    app.setStyleSheet(theme.STYLESHEET)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
