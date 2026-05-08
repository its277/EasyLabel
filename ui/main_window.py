from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QListWidget, QPushButton, QLabel, QSplitter, 
    QFileDialog, QMessageBox, QInputDialog, QColorDialog
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImageReader, QKeySequence, QShortcut
import os
import logging
import math
from core.database import DatabaseManager
from ui.canvas import AnnotationCanvas
from core.ai_engine import AIAutoAnnotator

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI-Assisted OBB Annotator")
        self.setGeometry(100, 100, 1200, 800)
        
        self.db_manager = None
        self.project_path = None
        self.current_image_id = None
        self.classes_map = {} # Maps class index in list to (id, name, color)
        self.images_map = {} # Maps image index to (id, path, status)
        self.annotator = None

        self._init_ui()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # --- Sidebar ---
        sidebar_widget = QWidget()
        sidebar_layout = QVBoxLayout(sidebar_widget)

        # Project Controls
        self.btn_new_project = QPushButton("New Project")
        self.btn_open_project = QPushButton("Open Project")
        self.btn_new_project.clicked.connect(self.create_new_project)
        self.btn_open_project.clicked.connect(self.open_project)

        sidebar_layout.addWidget(QLabel("Project Management"))
        sidebar_layout.addWidget(self.btn_new_project)
        sidebar_layout.addWidget(self.btn_open_project)

        # Image List
        sidebar_layout.addWidget(QLabel("Images"))
        self.list_images = QListWidget()
        self.list_images.currentRowChanged.connect(self.on_image_selected)
        sidebar_layout.addWidget(self.list_images)
        self.btn_add_image = QPushButton("Add Image")
        self.btn_add_image.clicked.connect(self.add_image)
        sidebar_layout.addWidget(self.btn_add_image)

        # Class List
        sidebar_layout.addWidget(QLabel("Classes"))
        self.list_classes = QListWidget()
        self.list_classes.currentRowChanged.connect(self.on_class_selected)
        sidebar_layout.addWidget(self.list_classes)
        self.btn_add_class = QPushButton("Add Class")
        self.btn_add_class.clicked.connect(self.add_class)
        sidebar_layout.addWidget(self.btn_add_class)

        # AI Engine (Phase 3)
        sidebar_layout.addWidget(QLabel("AI Engine & Export"))
        self.btn_load_model = QPushButton("Load Model (.onnx)")
        self.btn_auto_annotate = QPushButton("Auto-Annotate Current")
        self.btn_export = QPushButton("Export YOLO OBB")
        
        self.btn_load_model.clicked.connect(self.load_model)
        self.btn_auto_annotate.clicked.connect(self.auto_annotate)
        self.btn_export.clicked.connect(self.export_obb)
        
        self.btn_auto_annotate.setEnabled(False)
        self.btn_export.setEnabled(False)
        
        sidebar_layout.addWidget(self.btn_load_model)
        sidebar_layout.addWidget(self.btn_auto_annotate)
        sidebar_layout.addWidget(self.btn_export)

        sidebar_layout.addStretch()

        # --- Main Canvas Area ---
        self.canvas_view = AnnotationCanvas()
        self.canvas_view.itemAdded.connect(self.on_canvas_item_added)
        self.canvas_view.itemModified.connect(self.on_canvas_item_modified)
        self.canvas_view.itemDeleted.connect(self.on_canvas_item_deleted)

        splitter.addWidget(sidebar_widget)
        splitter.addWidget(self.canvas_view)
        splitter.setSizes([300, 900])
        
        self.enable_controls(False)

        # --- Keyboard Shortcuts ---
        shortcut_next = QShortcut(QKeySequence("Ctrl+Right"), self)
        shortcut_next.activated.connect(self.next_image)
        shortcut_prev = QShortcut(QKeySequence("Ctrl+Left"), self)
        shortcut_prev.activated.connect(self.prev_image)

    def enable_controls(self, enabled):
        self.btn_add_image.setEnabled(enabled)
        self.btn_add_class.setEnabled(enabled)
        self.btn_export.setEnabled(enabled)

    def create_new_project(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Create New Project", "", "SQLite Database (*.db)")
        if file_path:
            self._initialize_database(file_path)

    def open_project(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Project", "", "SQLite Database (*.db)")
        if file_path:
            self._initialize_database(file_path)

    def _initialize_database(self, db_path: str):
        if self.db_manager:
            self.db_manager.close()
        self.project_path = db_path
        self.db_manager = DatabaseManager(self.project_path)
        try:
            self.db_manager.connect()
            self.setWindowTitle(f"AI-Assisted OBB Annotator - {os.path.basename(self.project_path)}")
            self.enable_controls(True)
            self._refresh_ui_from_db()
            self.canvas_view.scene.clear()
        except Exception as e:
            QMessageBox.critical(self, "Database Error", f"Failed to initialize database:\n{str(e)}")
            self.db_manager = None

    def _refresh_ui_from_db(self):
        self.list_classes.clear()
        self.classes_map.clear()
        for idx, cls in enumerate(self.db_manager.get_classes()):
            self.list_classes.addItem(f"{cls[1]}")
            self.classes_map[idx] = cls # (id, name, color)
            
        self.list_images.clear()
        self.images_map.clear()
        for idx, img in enumerate(self.db_manager.get_images()):
            self.list_images.addItem(f"{os.path.basename(img[1])} [{img[2]}]")
            self.images_map[idx] = img # (id, path, status)

    def add_image(self):
        file_paths, _ = QFileDialog.getOpenFileNames(self, "Select Images", "", "Images (*.png *.jpg *.jpeg)")
        if file_paths:
            for path in file_paths:
                self.db_manager.add_image(path)
            self._refresh_ui_from_db()

    def add_class(self):
        name, ok = QInputDialog.getText(self, "Add Class", "Class Name:")
        if ok and name:
            color = QColorDialog.getColor()
            if color.isValid():
                self.db_manager.add_class(name, color.name())
                self._refresh_ui_from_db()

    def on_class_selected(self, index):
        if index in self.classes_map:
            cls_data = self.classes_map[index]
            self.canvas_view.current_class_id = cls_data[0]
            self.canvas_view.current_color = cls_data[2]

    def on_image_selected(self, index):
        if index in self.images_map:
            img_data = self.images_map[index]
            self.current_image_id = img_data[0]
            img_path = img_data[1]
            
            self.canvas_view.set_image(img_path)
            
            annotations = self.db_manager.get_annotations(self.current_image_id)
            for ann in annotations:
                ann_id, img_id, cls_id, cx, cy, w, h, angle = ann
                
                color = "#FF0000"
                for c in self.classes_map.values():
                    if c[0] == cls_id:
                        color = c[2]
                        break
                        
                self.canvas_view.add_obb_item(ann_id, cls_id, cx, cy, w, h, angle, color)

    def on_canvas_item_added(self, cx, cy, w, h, angle):
        if self.current_image_id is None or self.canvas_view.current_class_id is None:
            return
            
        cls_id = self.canvas_view.current_class_id
        color = self.canvas_view.current_color
        
        ann_id = self.db_manager.add_annotation(
            self.current_image_id, cls_id, cx, cy, w, h, angle
        )
        self.canvas_view.add_obb_item(ann_id, cls_id, cx, cy, w, h, angle, color)
        self._update_image_status()

    def on_canvas_item_modified(self, ann_id, cx, cy, w, h, angle):
        self.db_manager.cursor.execute('''
            UPDATE Annotations 
            SET center_x=?, center_y=?, width=?, height=?, angle=?
            WHERE id=?
        ''', (cx, cy, w, h, angle, ann_id))
        self.db_manager.conn.commit()

    def on_canvas_item_deleted(self, ann_id):
        self.db_manager.delete_annotation(ann_id)
        self._update_image_status()

    def _update_image_status(self):
        """Refresh the current image's status based on whether it has annotations."""
        if self.current_image_id is None or self.db_manager is None:
            return
        has_ann = self.db_manager.has_annotations(self.current_image_id)
        new_status = 'Annotated' if has_ann else 'Unannotated'
        self.db_manager.update_image_status(self.current_image_id, new_status)
        self._refresh_ui_from_db()

    def next_image(self):
        """Navigate to the next image in the list."""
        current = self.list_images.currentRow()
        if current < self.list_images.count() - 1:
            self.list_images.setCurrentRow(current + 1)

    def prev_image(self):
        """Navigate to the previous image in the list."""
        current = self.list_images.currentRow()
        if current > 0:
            self.list_images.setCurrentRow(current - 1)

    # --- Phase 3 AI Engine Methods ---
    def load_model(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Load ONNX Model", "", "ONNX Model (*.onnx)")
        if file_path:
            try:
                self.annotator = AIAutoAnnotator(file_path)
                self.btn_auto_annotate.setEnabled(True)
                QMessageBox.information(self, "Success", "Model loaded successfully!")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to load model:\n{str(e)}")

    def auto_annotate(self):
        if not self.annotator or self.current_image_id is None:
            return
            
        img_path = None
        for img in self.images_map.values():
            if img[0] == self.current_image_id:
                img_path = img[1]
                break
                
        if not img_path or not os.path.exists(img_path):
            QMessageBox.warning(self, "Warning", "Current image not found.")
            return

        try:
            predictions = self.annotator.predict(img_path)
            if not predictions:
                QMessageBox.information(self, "Info", "No objects detected.")
                return
                
            db_classes = {c[1]: c for c in self.db_manager.get_classes()}
            
            for pred in predictions:
                yolo_cls_id = pred['class_id']
                cls_name = f"Class {yolo_cls_id}"
                
                if cls_name not in db_classes:
                    colors = ["#FF0000", "#00FF00", "#0000FF", "#FFFF00", "#00FFFF", "#FF00FF"]
                    color = colors[yolo_cls_id % len(colors)]
                    cls_id = self.db_manager.add_class(cls_name, color)
                    db_classes[cls_name] = (cls_id, cls_name, color)
                    
            self._refresh_ui_from_db()
            
            for pred in predictions:
                yolo_cls_id = pred['class_id']
                cls_name = f"Class {yolo_cls_id}"
                cls_id = db_classes[cls_name][0]
                color = db_classes[cls_name][2]
                
                ann_id = self.db_manager.add_annotation(
                    self.current_image_id, cls_id, 
                    pred['cx'], pred['cy'], pred['w'], pred['h'], pred['angle']
                )
                self.canvas_view.add_obb_item(ann_id, cls_id, pred['cx'], pred['cy'], pred['w'], pred['h'], pred['angle'], color)
                
        except Exception as e:
            logging.error("Auto-annotation failed", exc_info=True)
            QMessageBox.critical(self, "Error", f"Inference failed:\n{str(e)}")

    def export_obb(self):
        if not self.db_manager:
            return
            
        export_dir = QFileDialog.getExistingDirectory(self, "Select Export Directory")
        if not export_dir:
            return
            
        images = self.db_manager.get_images()
        classes = self.db_manager.get_classes()
        class_name_to_idx = {c[1]: i for i, c in enumerate(classes)}
        
        with open(os.path.join(export_dir, "classes.txt"), "w") as f:
            for c in classes:
                f.write(f"{c[1]}\n")
                
        for img in images:
            img_id = img[0]
            img_path = img[1]
            base_name = os.path.splitext(os.path.basename(img_path))[0]
            txt_path = os.path.join(export_dir, f"{base_name}.txt")
            
            annotations = self.db_manager.get_annotations(img_id)
            if not annotations:
                continue
                
            img_w, img_h = 1.0, 1.0
            reader = QImageReader(img_path)
            size = reader.size()
            if size.isValid():
                img_w, img_h = size.width(), size.height()
                
            if img_w == 0 or img_h == 0:
                continue
                
            with open(txt_path, "w") as f:
                for ann in annotations:
                    ann_id, img_id_db, cls_id, cx, cy, w, h, angle = ann
                    
                    cls_idx = 0
                    for c in classes:
                        if c[0] == cls_id:
                            cls_idx = class_name_to_idx[c[1]]
                            break
                            
                    nx = cx / img_w
                    ny = cy / img_h
                    nw = w / img_w
                    nh = h / img_h
                    rad_angle = math.radians(angle)
                    
                    f.write(f"{cls_idx} {nx:.6f} {ny:.6f} {nw:.6f} {nh:.6f} {rad_angle:.6f}\n")
                    
        QMessageBox.information(self, "Export Complete", f"Annotations exported to {export_dir}")

    def closeEvent(self, event):
        if self.db_manager:
            self.db_manager.close()
        super().closeEvent(event)
