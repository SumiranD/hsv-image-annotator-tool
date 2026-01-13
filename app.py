# app.py
import sys
from PyQt5.QtWidgets import QApplication
from main_window import MainWindow

IMAGES_DIR = r"data"

def main():
    app = QApplication(sys.argv)
    win = MainWindow(IMAGES_DIR)
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
