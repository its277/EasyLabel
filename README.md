# AI-Assisted OBB Annotator

A lightweight, local AI-assisted image annotation tool designed for creating Oriented Bounding Boxes (OBB). Built with Python 3.10, PyQt6, and ONNX Runtime.

## Features

- **Project Management**: Create and load SQLite database projects (`.db` files) to seamlessly manage images, classes, and annotations.
- **Interactive Canvas**: Utilize a PyQt6 `QGraphicsView` canvas to manually create, edit, rotate, resize, and delete Oriented Bounding Boxes on images.
- **AI Auto-Annotation**: Load custom ONNX models (e.g., YOLO OBB models) to automatically detect and annotate objects in images with one click.
- **Export to YOLO OBB**: Export your annotations to the standard YOLO OBB format (normalized `cx, cy, w, h, angle`) ready for model training.
- **Image Status Tracking**: Images are automatically marked as "Annotated" or "Unannotated" based on the presence of annotations.

## Prerequisites

- Python 3.10 or higher
- Pip package manager

## Installation

1. Clone or download the repository to your local machine.
2. Navigate to the project directory:
   ```bash
   cd Annotate_app
   ```
3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Start the application by running the `main.py` script:

```bash
python main.py
```

### Workflow

1. **New/Open Project**: Use the sidebar to create a "New Project" or open an existing `.db` project.
2. **Add Images**: Click "Add Image" to import `.png`, `.jpg`, or `.jpeg` files.
3. **Define Classes**: Click "Add Class", enter a class name, and pick a distinct color.
4. **Annotate Manually**: Select an image and a class, then click and drag on the canvas to draw an OBB.
   - **Move**: Click and drag the box to reposition it.
   - **Resize**: Select the box, then drag any of the four corner handles to resize.
   - **Rotate**: Select the box, then drag the rotation handle (circle above the top edge) to rotate it.
   - **Delete**: Select the box and press `Delete` or `Backspace`.
5. **AI Auto-Annotation**:
   - Click "Load Model (.onnx)" to load your pre-trained ONNX model.
   - Click "Auto-Annotate Current" to let the AI predict and draw boxes on the active image.
6. **Export**: Once finished, click "Export YOLO OBB" to generate `.txt` files containing your annotations in the YOLO OBB format.

### Keyboard Shortcuts

| Shortcut         | Action                        |
|------------------|-------------------------------|
| `Ctrl + →`       | Next image                    |
| `Ctrl + ←`       | Previous image                |
| `Delete` / `Backspace` | Delete selected annotation |
| `Scroll Wheel`   | Zoom in / out                 |
| `Middle Mouse`   | Pan the canvas                |

## Project Structure

```
Annotate_app/
├── main.py                 # Application entry point
├── requirements.txt        # Python package dependencies
├── README.md               # This file
├── core/
│   ├── __init__.py
│   ├── ai_engine.py        # ONNX model inference, preprocessing, NMS
│   └── database.py         # SQLite database CRUD operations
└── ui/
    ├── __init__.py
    ├── main_window.py       # Primary PyQt6 UI layout and event handlers
    ├── canvas.py            # Interactive QGraphicsView canvas
    └── obb_item.py          # Custom QGraphicsItem for Oriented Bounding Boxes
```

## Export Format

The YOLO OBB export produces one `.txt` file per annotated image and a `classes.txt` file:

**`classes.txt`** — one class name per line, zero-indexed.

**Per-image `.txt`** — one annotation per line:
```
<class_index> <norm_cx> <norm_cy> <norm_w> <norm_h> <angle_radians>
```
All values are normalized to image dimensions. The angle is in radians.

## Changelog

### v0.2.0 — Bug Fixes & Improvements

**Fixed:**
- **Thin bounding boxes** — reduced pen width from 2px to 1px for cleaner annotations.
- **Resize handles now functional** — corner handles use `grabMouse()` to properly capture drag events, allowing real-time resizing of bounding boxes.
- **Rotation handle now functional** — rotation uses delta-angle tracking (mouse angle at press vs. current) for smooth, predictable rotation without wild spinning.
- **Dead code reference removed** — eliminated the non-existent `OGraphicsPixmapItem` check in `canvas.py` that could cause runtime issues.
- **SQLite foreign keys enforced** — added `PRAGMA foreign_keys = ON` so that `ON DELETE CASCADE` clauses in the schema actually work.
- **Image status now auto-updates** — images are automatically marked as "Annotated" or "Unannotated" in the sidebar when annotations are added or removed.

**Added:**
- Keyboard shortcuts for next/previous image navigation (`Ctrl+Right`, `Ctrl+Left`).
- `update_image_status()` and `has_annotations()` methods in `DatabaseManager`.
- Explicit `__init__.py` files for `core/` and `ui/` packages.

### v0.1.0 — Initial Release

- Core SQLite database schema and PyQt6 GUI skeleton.
- Interactive QGraphicsView canvas with OBB creation and deletion.
- ONNX Runtime integration for AI-driven auto-annotation.
- Export annotations to standard YOLO OBB format.
