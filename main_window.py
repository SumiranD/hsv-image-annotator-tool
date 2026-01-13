# main_window.py
from PyQt5.QtWidgets import QMainWindow
from ui_mainwindow import Ui_MainWindow
from PyQt5.QtCore import QTimer
from engine import ImageEngine


class MainWindow(QMainWindow, Ui_MainWindow):
    def __init__(self, images_dir: str):
        super().__init__()
        self.setupUi(self)  # builds widgets designed in Qt Designer

        self._syncing = False

        self.view_left.viewChanged.connect(lambda t, c: self._sync_view(self.view_right, t, c))
        self.view_right.viewChanged.connect(lambda t, c: self._sync_view(self.view_left, t, c))

        # Engine
        self.engine = ImageEngine(images_dir)

        # Wire buttons
        self.btn_prev.clicked.connect(self.prev_image)
        self.btn_next.clicked.connect(self.next_image)
        self.btn_undo.clicked.connect(self.undo_mask)
        self.btn_reset.clicked.connect(self.reset_masks)

        # Wire tolerance
        self.tol_slider.valueChanged.connect(self.on_tolerance_changed)
        self.tol_slider.setValue(self.engine.tolerance)
        self.lbl_tolerance_value.setText(str(self.engine.tolerance))

        # Wire view signals
        self.view_left.leftClicked.connect(self.on_left_click)
        self.view_left.rightClicked.connect(self.on_right_click)

        # Initial render
        self.refresh_views()
        QTimer.singleShot(0, self.refresh_views)

    def refresh_views(self):

        overlay = self.engine.get_overlay_bgr()
        mask_canvas = self.engine.get_mask_preview_bgr()

        self.view_left.set_image(overlay ,reset_view = True)
        if mask_canvas is not None:
            self.view_right.set_image(mask_canvas, reset_view = True)
        else:
            self.view_right.set_image(self.engine.get_original_bgr())

        idx = self.engine.get_index() + 1
        total = self.engine.count()
        path = self.engine.get_path()
        masks = len(self.engine.multiple_masks)
        tol = self.engine.tolerance

        self.lbl_status.setText(f"[{idx}/{total}] {path} | masks={masks} | tol={tol}")

    def on_tolerance_changed(self, val: int):
        self.engine.set_tolerance(val)
        self.lbl_tolerance_value.setText(str(self.engine.tolerance))
        self.refresh_views()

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
        # Right click == undo 
        self.undo_mask()

    def _sync_view(self, target_view, transform, center_scene):
        if self._syncing:
            return
        self._syncing = True
        try:
            target_view.set_view_state(transform, center_scene)
        finally:
            self._syncing = False

