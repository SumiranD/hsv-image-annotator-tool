# ui_main.py
print("ui_main.py LOADED")

import cv2
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
    QMainWindow,
)

from engine import ImageEngine
from viewer import GraphicsImageView


IMAGES_DIR = r"C:\Crimson\hsv\data"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HSV Labeler (Milestone 3: Controls Wired)")

        # Engine
        self.engine = ImageEngine(IMAGES_DIR)

        # Views
        self.view_left = GraphicsImageView()
        self.view_right = GraphicsImageView()

        self.view_left.leftClicked.connect(self.on_left_click)
        self.view_left.rightClicked.connect(self.on_right_click)



        self._syncing_views = False

        self.view_left.viewChanged.connect(lambda t, c: self._sync_views(src="L", transform=t, center=c))
        self.view_right.viewChanged.connect(lambda t, c: self._sync_views(src="R", transform=t, center=c))


        # Buttons
        self.btn_prev = QPushButton("<< Prev")
        self.btn_next = QPushButton("Next >>")
        self.btn_undo = QPushButton("Undo")
        self.btn_reset = QPushButton("Reset")

        self.btn_prev.clicked.connect(self.prev_image)
        self.btn_next.clicked.connect(self.next_image)
        self.btn_undo.clicked.connect(self.undo_mask)
        self.btn_reset.clicked.connect(self.reset_masks)

        # Tolerance slider
        self.tol_label = QLabel(f"Tolerance: {self.engine.tolerance}")
        self.tol_slider = QSlider(Qt.Horizontal)
        self.tol_slider.setMinimum(1)
        self.tol_slider.setMaximum(20)
        self.tol_slider.setValue(self.engine.tolerance)
        self.tol_slider.valueChanged.connect(self.on_tolerance_changed)
        self.tol_slider.setFixedHeight(30)
        # self.tol_slider.setStyleSheet("background: yellow;")


        # Layout
        # Layout (forced visibility)
        top = QHBoxLayout()
        top.addWidget(self.btn_prev)
        top.addWidget(self.btn_next)
        top.addWidget(self.btn_undo)
        top.addWidget(self.btn_reset)
        top.addStretch()

        tol_row = QHBoxLayout()
        tol_row.addWidget(QLabel("Tolerance"))
        tol_row.addWidget(self.tol_slider)

        views = QHBoxLayout()
        views.addWidget(self.view_left)
        views.addWidget(self.view_right)

        root = QVBoxLayout()
        root.addLayout(top)
        root.addLayout(tol_row)
        root.addLayout(views)

        container = QWidget()
        container.setLayout(root)
        self.setCentralWidget(container)


        self.resize(1400, 800)

        # Initial render
        self.refresh_views()

    def refresh_views(self):
        overlay = self.engine.get_overlay_bgr()
        mask_canvas = self.engine.get_mask_canvas_bgr()

        self.view_left.set_image(overlay)
        if mask_canvas is not None:
            self.view_right.set_image(mask_canvas)
        else:
            self.view_right.set_image(self.engine.get_original_bgr())

        path = self.engine.get_path()
        idx = self.engine.get_index()
        total = self.engine.count()
        print(f"[{idx+1}/{total}] {path} | masks={len(self.engine.multiple_masks)} | tol={self.engine.tolerance}")


    def on_tolerance_changed(self, val):
        self.engine.set_tolerance(val)
        self.tol_label.setText(f"Tolerance: {self.engine.tolerance}")
        print("tolerance ->", self.engine.tolerance)

    def next_image(self):
        self.engine.next()
        self.refresh_views()

    def prev_image(self):
        self.engine.prev()
        self.refresh_views()

    def undo_mask(self):
        self.engine.undo()
        self.refresh_views()

    def reset_masks(self):
        self.engine.reset_masks()
        self.refresh_views()

    def on_left_click(self, x, y):
        self.engine.pick_at(x, y)
        self.refresh_views()


    def on_right_click(self, x, y):
        print("RIGHT click: (later this will be UNDO)")

    def on_right_click(self, x, y):
        # right click behaves like your old tool: undo
        self.undo_mask()

    def _sync_views(self, src: str, transform, center):
        if self._syncing_views:
            return

        self._syncing_views = True
        try:
            if src == "L":
                self.view_right.set_view_state(transform, center)
            else:
                self.view_left.set_view_state(transform, center)
        finally:
            self._syncing_views = False

