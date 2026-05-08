import math
from PyQt6.QtWidgets import QGraphicsObject, QGraphicsItem, QGraphicsEllipseItem, QGraphicsLineItem
from PyQt6.QtCore import Qt, QPointF, QRectF, pyqtSignal
from PyQt6.QtGui import QPen, QBrush, QColor, QCursor


class HandleItem(QGraphicsEllipseItem):
    """Interactive handle for resizing or rotating an OBB item.

    handle_type mapping:
        0 = Top-Left, 1 = Top-Right, 2 = Bottom-Right, 3 = Bottom-Left
        4 = Rotation handle (above the top edge)
    """

    def __init__(self, parent, handle_type, size=8):
        super().__init__(-size / 2, -size / 2, size, size, parent)
        self.handle_type = handle_type
        self.parent_obb = parent
        self.setAcceptHoverEvents(True)

        # Handles should not be independently selectable or movable;
        # all interaction is forwarded to the parent OBB via mouse-grab.
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)

        self.setBrush(QBrush(QColor(255, 255, 255)))
        self.setPen(QPen(QColor(0, 0, 0), 1))
        self.setZValue(1)

        # Visual cursor feedback
        if self.handle_type == 4:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        else:
            self.setCursor(QCursor(Qt.CursorShape.SizeFDiagCursor))

        self._grabbed = False

    # --- Mouse event forwarding via grabMouse/ungrabMouse ---

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._grabbed = True
            self.grabMouse()
            self.parent_obb.handle_press(self.handle_type, event)
        event.accept()

    def mouseMoveEvent(self, event):
        if self._grabbed:
            self.parent_obb.handle_move(self.handle_type, event)
        event.accept()

    def mouseReleaseEvent(self, event):
        if self._grabbed:
            self._grabbed = False
            self.ungrabMouse()
            self.parent_obb.handle_release(self.handle_type, event)
        event.accept()


class OBBItem(QGraphicsObject):
    """A graphics item representing an Oriented Bounding Box annotation.

    The item's position (pos()) corresponds to the center of the box.
    Rotation is applied via Qt's built-in setRotation().
    """

    geometryChangedSignal = pyqtSignal()

    def __init__(self, annotation_id, class_id, cx, cy, w, h, angle, color_hex="#FF0000"):
        super().__init__()
        self.annotation_id = annotation_id
        self.class_id = class_id
        self.box_width = max(w, 10)
        self.box_height = max(h, 10)
        self.color = QColor(color_hex)

        self.setPos(cx, cy)
        self.setRotation(angle)

        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

        # Pen — thin 1px outline for clean annotations
        self.pen = QPen(self.color, 1)

        # Handles (4 corners + 1 rotation)
        self.handles = []
        for i in range(5):
            h_item = HandleItem(self, i)
            self.handles.append(h_item)

        # Dashed line from top edge center to rotation handle
        self.rot_line = QGraphicsLineItem(self)
        self.rot_line.setPen(QPen(self.color, 1, Qt.PenStyle.DashLine))

        self._update_handles()

        # State for handle interaction
        self._interacting_handle = None
        self._start_angle_rad = 0.0     # angle from center to mouse at press time
        self._start_rotation = 0.0      # item rotation at press time

    def boundingRect(self):
        # Include handle sizes in bounding rect, plus rotation handle offset
        padding = 20
        rot_offset = 30
        return QRectF(
            -self.box_width / 2 - padding,
            -self.box_height / 2 - padding - rot_offset,
            self.box_width + 2 * padding,
            self.box_height + 2 * padding + rot_offset,
        )

    def paint(self, painter, option, widget=None):
        # Show/hide handles and rotation line based on selection
        is_selected = self.isSelected()
        if is_selected:
            self.pen.setStyle(Qt.PenStyle.DashLine)
        else:
            self.pen.setStyle(Qt.PenStyle.SolidLine)

        for h in self.handles:
            h.setVisible(is_selected)
        self.rot_line.setVisible(is_selected)

        painter.setPen(self.pen)
        rect = QRectF(-self.box_width / 2, -self.box_height / 2, self.box_width, self.box_height)
        painter.drawRect(rect)

    # --- Handle positions ---

    def _update_handles(self):
        hw = self.box_width / 2
        hh = self.box_height / 2

        # 0=TL, 1=TR, 2=BR, 3=BL
        self.handles[0].setPos(-hw, -hh)
        self.handles[1].setPos(hw, -hh)
        self.handles[2].setPos(hw, hh)
        self.handles[3].setPos(-hw, hh)

        # Rotation handle above the top edge
        rot_offset = 30
        self.handles[4].setPos(0, -hh - rot_offset)
        self.rot_line.setLine(0, -hh, 0, -hh - rot_offset)

    # --- Handle interaction ---

    def handle_press(self, handle_type, event):
        self._interacting_handle = handle_type
        if handle_type == 4:
            # Record the starting angle (mouse → center) and current rotation
            scene_pos = event.scenePos()
            center = self.scenePos()
            dx = scene_pos.x() - center.x()
            dy = scene_pos.y() - center.y()
            self._start_angle_rad = math.atan2(dy, dx)
            self._start_rotation = self.rotation()

    def handle_move(self, handle_type, event):
        if self._interacting_handle is None:
            return

        if handle_type == 4:
            # --- Rotation ---
            scene_pos = event.scenePos()
            center = self.scenePos()
            dx = scene_pos.x() - center.x()
            dy = scene_pos.y() - center.y()
            current_angle_rad = math.atan2(dy, dx)
            delta_deg = math.degrees(current_angle_rad - self._start_angle_rad)
            self.setRotation(self._start_rotation + delta_deg)
        else:
            # --- Resizing via corner drag ---
            local_pos = self.mapFromScene(event.scenePos())

            new_hw = max(abs(local_pos.x()), 5)
            new_hh = max(abs(local_pos.y()), 5)

            self.prepareGeometryChange()
            self.box_width = new_hw * 2
            self.box_height = new_hh * 2
            self._update_handles()

        self.update()

    def handle_release(self, handle_type, event):
        self._interacting_handle = None
        self.geometryChangedSignal.emit()

    # --- Qt item-change notification ---

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged or \
           change == QGraphicsItem.GraphicsItemChange.ItemRotationHasChanged:
            self.geometryChangedSignal.emit()
        return super().itemChange(change, value)
