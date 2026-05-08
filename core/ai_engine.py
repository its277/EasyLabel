import onnxruntime as ort
import numpy as np
import cv2
import logging
import math
from shapely.geometry import Polygon

class AIAutoAnnotator:
    def __init__(self, model_path: str, conf_thresh=0.25, iou_thresh=0.45):
        self.conf_thresh = conf_thresh
        self.iou_thresh = iou_thresh
        try:
            # You can add 'CUDAExecutionProvider' to providers list if needed for GPU
            self.session = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
            self.input_name = self.session.get_inputs()[0].name
            
            # Determine input size from model
            input_shape = self.session.get_inputs()[0].shape
            # Typically [1, 3, H, W]
            self.input_height = input_shape[2] if isinstance(input_shape[2], int) else 640
            self.input_width = input_shape[3] if isinstance(input_shape[3], int) else 640
            logging.info(f"Loaded ONNX model: {model_path}. Input shape: {self.input_height}x{self.input_width}")
        except Exception as e:
            logging.error(f"Failed to load ONNX model: {e}")
            raise e

    def preprocess(self, img):
        # Letterbox resize
        shape = img.shape[:2]  # current shape [height, width]
        new_shape = (self.input_height, self.input_width)
        
        r = min(new_shape[0] / shape[0], new_shape[1] / shape[1])
        new_unpad = int(round(shape[1] * r)), int(round(shape[0] * r))
        dw, dh = new_shape[1] - new_unpad[0], new_shape[0] - new_unpad[1]
        
        dw /= 2  # divide padding into 2 sides
        dh /= 2

        if shape[::-1] != new_unpad:  # resize
            img = cv2.resize(img, new_unpad, interpolation=cv2.INTER_LINEAR)
        
        top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
        left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
        img = cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(114, 114, 114))

        # HWC to CHW, BGR to RGB
        img = img.transpose((2, 0, 1))[::-1]  
        img = np.ascontiguousarray(img)
        
        # Normalize
        img = img.astype(np.float32) / 255.0
        img = np.expand_dims(img, axis=0) # Add batch dimension
        
        return img, r, (dw, dh)

    def get_obb_polygon(self, cx, cy, w, h, angle):
        # Angle in radians
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        # Calculate the 4 corners
        dx = w / 2
        dy = h / 2
        
        # Points before rotation
        pts = [
            (-dx, -dy),
            ( dx, -dy),
            ( dx,  dy),
            (-dx,  dy)
        ]
        
        rotated_pts = []
        for x, y in pts:
            rx = cx + x * cos_a - y * sin_a
            ry = cy + x * sin_a + y * cos_a
            rotated_pts.append((rx, ry))
            
        return Polygon(rotated_pts)

    def calculate_iou(self, poly1, poly2):
        if not poly1.intersects(poly2):
            return 0.0
        inter_area = poly1.intersection(poly2).area
        union_area = poly1.union(poly2).area
        return inter_area / union_area if union_area > 0 else 0.0

    def non_max_suppression(self, boxes, scores, class_ids, angles):
        indices = np.argsort(scores)[::-1]
        keep = []
        
        polygons = [self.get_obb_polygon(b[0], b[1], b[2], b[3], a) for b, a in zip(boxes, angles)]
        
        while len(indices) > 0:
            current = indices[0]
            keep.append(current)
            
            if len(indices) == 1:
                break
                
            rest_indices = indices[1:]
            ious = np.array([self.calculate_iou(polygons[current], polygons[i]) for i in rest_indices])
            
            # Keep those with IoU < threshold
            indices = rest_indices[ious < self.iou_thresh]
            
        return keep

    def predict(self, image_path):
        """
        Runs prediction and returns a list of dictionaries:
        [{'class_id': int, 'cx': float, 'cy': float, 'w': float, 'h': float, 'angle': float, 'conf': float}]
        """
        img0 = cv2.imread(image_path)
        if img0 is None:
            logging.error(f"Could not read image: {image_path}")
            return []
            
        img, ratio, (dw, dh) = self.preprocess(img0)
        
        # Run inference
        outputs = self.session.run(None, {self.input_name: img})
        
        # Output shape is typically [1, 4 + num_classes + 1, anchors]
        preds = outputs[0][0] # [N, anchors]
        preds = preds.transpose() # [anchors, N]
        
        num_classes = preds.shape[1] - 5
        
        boxes = preds[:, :4] # cx, cy, w, h
        class_probs = preds[:, 4:4+num_classes]
        angles = preds[:, -1] # last column is angle (in radians)
        
        # Max class probability for each anchor
        class_ids = np.argmax(class_probs, axis=1)
        scores = np.max(class_probs, axis=1)
        
        # Filter by confidence
        mask = scores > self.conf_thresh
        
        boxes = boxes[mask]
        scores = scores[mask]
        class_ids = class_ids[mask]
        angles = angles[mask]
        
        if len(boxes) == 0:
            return []
            
        # Scale boxes back to original image
        boxes[:, 0] = (boxes[:, 0] - dw) / ratio # cx
        boxes[:, 1] = (boxes[:, 1] - dh) / ratio # cy
        boxes[:, 2] = boxes[:, 2] / ratio # w
        boxes[:, 3] = boxes[:, 3] / ratio # h
        
        # Apply NMS
        keep_indices = self.non_max_suppression(boxes, scores, class_ids, angles)
        
        results = []
        for i in keep_indices:
            # Convert angle from radians to degrees for UI, and flip sign if needed 
            # (YOLO OBB usually defines angle such that we might need to adjust for UI coordinate space)
            # YOLO: angle in radians. PyQt: angle in degrees.
            deg_angle = math.degrees(angles[i])
            results.append({
                'class_id': int(class_ids[i]),
                'cx': float(boxes[i, 0]),
                'cy': float(boxes[i, 1]),
                'w': float(boxes[i, 2]),
                'h': float(boxes[i, 3]),
                'angle': deg_angle,
                'conf': float(scores[i])
            })
            
        return results
