import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import Qt

from qfluentwidgets.common.style_sheet import setTheme, Theme

from app.db import init_db
from app.ui.main_window import MainWindow

import resources.resources_rc

VERSION = "1.0.0"


def main():
    init_db(VERSION)

    app = QApplication(sys.argv)
    app.setApplicationName("Douyin Toolkit")
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(QIcon(":/icons/favicon.png"))

    setTheme(Theme.DARK)

    w = MainWindow()
    w.setWindowIcon(QIcon(":/icons/favicon.png"))
    w.setWindowTitle(f"Douyin Toolkit v{VERSION}")
    w.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()