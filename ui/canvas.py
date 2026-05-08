from PyQt6.QtWidgets import QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QMessageBox
from PyQt6.QtCore import Qt, pyqtSignal, QPointF
from PyQt6.QtGui import QPainter, QPixmap, QWheelEvent, QMouseEvent
import os

from ui.obb_item import OBBItem

class AnnotationCanvas(QGraphicsView):
    itemDeleted = pyqtSignal(int) # Emits annotation_id
    itemModified = pyqtSignal(int, float, float, float, float, float) # id, cx, cy, w, h, angle
    itemAdded = pyqtSignal(float, float, float, float, float) # cx, cy, w, h, angle

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Zoom/Pan Setup
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # State
        self._is_panning = False
        self._pan_start = QPointF()
        
        self._is_drawing = False
        self._draw_start = QPointF()
        self._temp_rect = None
        
        self.current_image_item = None
        self.current_class_id = None # Set this externally from main window
        self.current_color = "#FF0000"

    def set_image(self, image_path):
        self.scene.clear()
        self.current_image_item = None
        
        if not os.path.exists(image_path):
            QMessageBox.warning(self, "Error", f"Image not found: {image_path}")
            return
            
        pixmap = QPixmap(image_path)
        self.current_image_item = self.scene.addPixmap(pixmap)
        self.current_image_item.setZValue(-1) # Always at bottom
        self.setSceneRect(0, 0, pixmap.width(), pixmap.height())
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def add_obb_item(self, ann_id, class_id, cx, cy, w, h, angle, color="#FF0000"):
        item = OBBItem(ann_id, class_id, cx, cy, w, h, angle, color)
        item.geometryChangedSignal.connect(lambda: self._on_item_modified(item))
        self.scene.addItem(item)
        return item

    def _on_item_modified(self, item):
        self.itemModified.emit(
            item.annotation_id,
            item.x(), item.y(),
            item.box_width, item.box_height,
            item.rotation()
        )

    # --- Mouse and Keyboard Events ---

    def wheelEvent(self, event: QWheelEvent):
        # Zoom in/out
        zoom_in_factor = 1.15
        zoom_out_factor = 1 / zoom_in_factor

        if event.angleDelta().y() > 0:
            self.scale(zoom_in_factor, zoom_in_factor)
        else:
            self.scale(zoom_out_factor, zoom_out_factor)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._is_panning = True
            self._pan_start = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
            
        if event.button() == Qt.MouseButton.LeftButton:
            # Check if clicked on an existing item (excluding the background image)
            item = self.itemAt(event.position().toPoint())
            if item and not isinstance(item, QGraphicsPixmapItem):
                super().mousePressEvent(event)
                return
            
            # Start drawing new OBB
            if self.current_class_id is not None and self.current_image_item is not None:
                self._is_drawing = True
                self._draw_start = self.mapToScene(event.position().toPoint())
                
                # Visual temporary rectangle
                self._temp_rect = self.scene.addRect(
                    self._draw_start.x(), self._draw_start.y(), 0, 0,
                    pen=Qt.GlobalColor.red
                )
                
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_panning:
            delta = event.position() - self._pan_start
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            self._pan_start = event.position()
            event.accept()
            return
            
        if self._is_drawing and self._temp_rect:
            current_pos = self.mapToScene(event.position().toPoint())
            
            x = min(self._draw_start.x(), current_pos.x())
            y = min(self._draw_start.y(), current_pos.y())
            w = abs(self._draw_start.x() - current_pos.x())
            h = abs(self._draw_start.y() - current_pos.y())
            
            self._temp_rect.setRect(x, y, w, h)
            
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._is_panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
            
        if event.button() == Qt.MouseButton.LeftButton and self._is_drawing:
            self._is_drawing = False
            if self._temp_rect:
                rect = self._temp_rect.rect()
                self.scene.removeItem(self._temp_rect)
                self._temp_rect = None
                
                if rect.width() > 5 and rect.height() > 5:
                    # Emit add event with center_x, center_y
                    cx = rect.x() + rect.width() / 2
                    cy = rect.y() + rect.height() / 2
                    self.itemAdded.emit(cx, cy, rect.width(), rect.height(), 0.0)
                    
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Delete or event.key() == Qt.Key.Key_Backspace:
            selected_items = self.scene.selectedItems()
            for item in selected_items:
                if isinstance(item, OBBItem) or (hasattr(item, 'parent_obb') and getattr(item, 'parent_obb')):
                    obb = item.parent_obb if hasattr(item, 'parent_obb') else item
                    self.itemDeleted.emit(obb.annotation_id)
                    self.scene.removeItem(obb)
        super().keyPressEvent(event)
