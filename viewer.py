# viewer.py
import cv2
import numpy as np
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QImage, QPixmap, QTransform, QPainter
from PyQt5.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsPixmapItem

class GraphicsImageView(QGraphicsView):


    leftClicked = pyqtSignal(int, int)
    rightClicked = pyqtSignal(int, int)
    viewChanged = pyqtSignal(QTransform, object)
    

    def __init__(self, parent=None):
        super().__init__(parent)

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pix_item = QGraphicsPixmapItem()
        self._scene.addItem(self._pix_item)
        
        self._has_image = False
        self._img_w = 0
        self._img_h = 0

        # Zoom behavior
        self._fit_zoom = None # minimum allowed zoom (dynamic)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
           
        # smoother updates
        # self.setRenderHint(QPainter.Antialiasing, True)
        self.setRenderHint(QPainter.SmoothPixmapTransform, True)

    def _emit_view_changed(self):
        center_scene = self.mapToScene(self.viewport().rect().center())
        self.viewChanged.emit(self.transform(), center_scene)

    def set_view_state(self, transform: QTransform, center_scene):
        """Apply a view state without emitting recursive sync."""
        self.setTransform(transform)
        self.centerOn(center_scene)

    def wheelEvent(self, event):
        if not self._has_image:
            return

        # Zoom direction
        zoom_in = event.angleDelta().y() > 0
        factor = 1.15 if zoom_in else 1 / 1.15

        # Current zoom level (Qt stores it in the transform)
        current_zoom = self.transform().m11()
        new_zoom = current_zoom * factor

        if self._fit_zoom is not None and new_zoom < self._fit_zoom:
            factor = self._fit_zoom / current_zoom

        # Optional: clamp zoom-in too
        MAX_ZOOM = 10.0
        if new_zoom > MAX_ZOOM:
            factor = MAX_ZOOM / current_zoom

        # Apply clamped zoom
        self.scale(factor, factor)

        # Sync other view
        self._emit_view_changed()

        event.accept()


    # def mousePressEvent(self, event):

    #     scene_pos = self.mapToScene(event.pos())
    #     x = int(scene_pos.x())
    #     y = int(scene_pos.y())

    #     if event.button() == Qt.LeftButton:
    #         self.leftClicked.emit(x, y)
    #     elif event.button() == Qt.RightButton:
    #         self.rightClicked.emit(x, y)

    #     super().mousePressEvent(event)

    def mousePressEvent(self, event):
        if not self._has_image:
            return

        scene_pos = self.mapToScene(event.pos())
        x = int(scene_pos.x())
        y = int(scene_pos.y())

        # ✅ Bound clicks to image area
        if not (0 <= x < self._img_w and 0 <= y < self._img_h):
            event.ignore()
            return

        if event.button() == Qt.LeftButton:
            self.leftClicked.emit(x, y)
            event.accept()
            return

        if event.button() == Qt.RightButton:
            self.rightClicked.emit(x, y)
            event.accept()
            return

        super().mousePressEvent(event)


    def set_image(self, bgr_img: np.ndarray, *, reset_view: bool = False):
        if bgr_img is None:
            raise ValueError("set_image got None")
        if not isinstance(bgr_img, np.ndarray):
            raise TypeError("set_image expects numpy ndarray")
        if bgr_img.ndim != 3 or bgr_img.shape[2] != 3:
            raise ValueError("set_image expects shape (H,W,3) BGR")

        rgb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]

        first_time = not self._has_image
        size_changed = (w != self._img_w) or (h != self._img_h)

        old_transform = self.transform()
        old_h = self.horizontalScrollBar().value()
        old_v = self.verticalScrollBar().value()

        self._img_w, self._img_h = w, h

        self._rgb = rgb
        qimg = QImage(self._rgb.data, w, h, self._rgb.strides[0], QImage.Format_RGB888)
        pix = QPixmap.fromImage(qimg)

        self._pix_item.setPixmap(pix)
        self._scene.setSceneRect(self._pix_item.boundingRect())
        self._has_image = True

        if reset_view or first_time or size_changed:
            self.resetTransform()
            self.fitInView(self._scene.sceneRect(), Qt.KeepAspectRatio)
            self._fit_zoom = self.transform().m11()
        else:
            # keep zoom/pan on overlay refresh
            self.setTransform(old_transform)
            self.horizontalScrollBar().setValue(old_h)
            self.verticalScrollBar().setValue(old_v)
            
