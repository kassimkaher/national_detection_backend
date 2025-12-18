"""
Document detection module using YOLOv8.
Handles loading, inference, and bounding box extraction for documents.
"""
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from app.core.config import settings

logger = logging.getLogger(__name__)


class DocumentDetector:
    """
    YOLOv8-based document detector.
    Detects document boundaries in images with confidence scores.
    Supports separate models for front and back national ID detection.
    """
    
    def __init__(
        self,
        model_path: Optional[Path] = None,
        front_model_path: Optional[Path] = None,
        back_model_path: Optional[Path] = None,
        national_front_model_path: Optional[Path] = None,
        national_back_model_path: Optional[Path] = None,
        confidence_threshold: Optional[float] = None,
        device: Optional[str] = None
    ):
        """
        Initialize the document detector.
        
        Args:
            model_path: Path to YOLOv8 model weights (general). Defaults to settings.
            front_model_path: Path to refugee front ID model. Defaults to settings.
            back_model_path: Path to refugee back ID model. Defaults to settings.
            national_front_model_path: Path to national front ID model. Defaults to settings.
            national_back_model_path: Path to national back ID model. Defaults to settings.
            confidence_threshold: Minimum confidence for detections. Defaults to settings.
            device: Device for inference ('cuda', 'cpu', 'mps'). Defaults to settings.
        """
        self.model_path = model_path or settings.yolo_model_path
        self.front_model_path = front_model_path or settings.yolo_front_model_path
        self.back_model_path = back_model_path or settings.yolo_back_model_path
        self.national_front_model_path = national_front_model_path or settings.yolo_national_front_model_path
        self.national_back_model_path = national_back_model_path or settings.yolo_national_back_model_path
        self.confidence_threshold = confidence_threshold or settings.yolo_confidence_threshold
        self.device = device or settings.device
        
        # Validate device
        if self.device == "cuda" and not torch.cuda.is_available():
            logger.warning("CUDA not available, falling back to CPU")
            self.device = "cpu"
        elif self.device == "mps" and not torch.backends.mps.is_available():
            logger.warning("MPS not available, falling back to CPU")
            self.device = "cpu"
        
        # Store models for different card types and faces
        self.model: Optional[YOLO] = None
        self.front_model: Optional[YOLO] = None  # refugee front
        self.back_model: Optional[YOLO] = None   # refugee back
        self.national_front_model: Optional[YOLO] = None
        self.national_back_model: Optional[YOLO] = None
        
        # Load models
        self._load_model()
        self._load_front_model()
        self._load_back_model()
        self._load_national_front_model()
        self._load_national_back_model()
    
    def _load_model(self):
        """Load YOLOv8 general model from weights file."""
        try:
            logger.info(f"Loading YOLOv8 general model from {self.model_path}")
            
            # If model doesn't exist, download pretrained
            if not self.model_path.exists():
                logger.info("Model not found, downloading YOLOv8m pretrained weights...")
                self.model = YOLO("yolov8m.pt")  # Downloads automatically
            else:
                self.model = YOLO(str(self.model_path))
            
            # Move model to device
            self.model.to(self.device)
            logger.info(f"General model loaded successfully on {self.device}")
            
        except Exception as e:
            logger.error(f"Failed to load YOLOv8 general model: {e}")
            raise
    
    def _load_front_model(self):
        """Load YOLOv8 front ID model."""
        try:
            if self.front_model_path.exists():
                logger.info(f"Loading front ID model from {self.front_model_path}")
                self.front_model = YOLO(str(self.front_model_path))
                self.front_model.to(self.device)
                logger.info(f"Front ID model loaded successfully on {self.device}")
            else:
                logger.warning(f"Front ID model not found at {self.front_model_path}")
        except Exception as e:
            logger.error(f"Failed to load front ID model: {e}")
            # Don't raise - allow system to work with general model
    
    def _load_back_model(self):
        """Load YOLOv8 refugee back ID model."""
        try:
            if self.back_model_path.exists():
                logger.info(f"Loading refugee back ID model from {self.back_model_path}")
                self.back_model = YOLO(str(self.back_model_path))
                self.back_model.to(self.device)
                logger.info(f"Refugee back ID model loaded successfully on {self.device}")
            else:
                logger.warning(f"Refugee back ID model not found at {self.back_model_path}")
        except Exception as e:
            logger.error(f"Failed to load refugee back ID model: {e}")
            # Don't raise - allow system to work with general model
    
    def _load_national_front_model(self):
        """Load YOLOv8 national front ID model."""
        try:
            if self.national_front_model_path.exists():
                logger.info(f"Loading national front ID model from {self.national_front_model_path}")
                self.national_front_model = YOLO(str(self.national_front_model_path))
                self.national_front_model.to(self.device)
                logger.info(f"National front ID model loaded successfully on {self.device}")
            else:
                logger.warning(f"National front ID model not found at {self.national_front_model_path}")
        except Exception as e:
            logger.error(f"Failed to load national front ID model: {e}")
            # Don't raise - allow system to work with general model
    
    def _load_national_back_model(self):
        """Load YOLOv8 national back ID model."""
        try:
            if self.national_back_model_path.exists():
                logger.info(f"Loading national back ID model from {self.national_back_model_path}")
                self.national_back_model = YOLO(str(self.national_back_model_path))
                self.national_back_model.to(self.device)
                logger.info(f"National back ID model loaded successfully on {self.device}")
            else:
                logger.warning(f"National back ID model not found at {self.national_back_model_path}")
        except Exception as e:
            logger.error(f"Failed to load national back ID model: {e}")
            # Don't raise - allow system to work with general model
    
    def detect(
        self,
        image: np.ndarray,
        return_crops: bool = False,
        face: Optional[str] = None,
        card_type: Optional[str] = None
    ) -> Dict:
        """
        Detect documents in an image.
        
        Args:
            image: Input image as numpy array (BGR format from OpenCV).
            return_crops: Whether to return cropped document images.
            face: Which face to detect ('front', 'back', or None for general).
            card_type: Which card type ('refugee', 'national', or None for general).
        
        Returns:
            Dictionary containing:
                - found: Boolean indicating if document was detected
                - confidence: Detection confidence score
                - bbox: Bounding box as [x, y, width, height]
                - original_shape: Original image shape (height, width)
                - crops: List of cropped document images (if return_crops=True)
        """
        # Select appropriate model based on card_type and face
        model_to_use = self.model
        model_name = "general"
        
        if card_type == "refugee":
            if face == "front" and self.front_model is not None:
                model_to_use = self.front_model
                model_name = "refugee front"
            elif face == "back" and self.back_model is not None:
                model_to_use = self.back_model
                model_name = "refugee back"
        elif card_type == "national":
            if face == "front" and self.national_front_model is not None:
                model_to_use = self.national_front_model
                model_name = "national front"
            elif face == "back" and self.national_back_model is not None:
                model_to_use = self.national_back_model
                model_name = "national back"
        
        logger.info(f"Using {model_name} model for detection")
        
        if model_to_use is None:
            raise RuntimeError("Model not loaded")
        
        try:
            # Run inference with selected model
            results = model_to_use.predict(
                image,
                conf=self.confidence_threshold,
                device=self.device,
                verbose=False
            )
            
            # Extract detections
            detections = []
            crops = []
            
            if len(results) > 0 and len(results[0].boxes) > 0:
                boxes = results[0].boxes
                
                for i, box in enumerate(boxes):
                    # Extract box coordinates (xyxy format)
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    confidence = float(box.conf[0].cpu().numpy())
                    cls = int(box.cls[0].cpu().numpy())
                    
                    # Get class name from model
                    class_name = model_to_use.names[cls] if hasattr(model_to_use, 'names') else f"class_{cls}"
                    
                    # Convert to xywh format
                    x, y, w, h = int(x1), int(y1), int(x2 - x1), int(y2 - y1)
                    
                    detection = {
                        "confidence": confidence,
                        "bbox": [x, y, w, h],
                        "class_name": class_name,
                        "found": True
                    }
                    detections.append(detection)
                    
                    # Extract crop if requested with 1 pixel padding on all sides
                    if return_crops:
                        img_height, img_width = image.shape[:2]
                        
                        # Add 1 pixel padding, ensuring we don't go out of bounds
                        crop_x1 = max(0, x - 1)
                        crop_y1 = max(0, y - 1)
                        crop_x2 = min(img_width, x + w + 1)
                        crop_y2 = min(img_height, y + h + 1)
                        
                        crop = image[crop_y1:crop_y2, crop_x1:crop_x2]
                        crops.append(crop)
            
            # Return all detections sorted by confidence
            if detections:
                # Sort detections by confidence (highest first)
                detections.sort(key=lambda d: d["confidence"], reverse=True)
                
                logger.info(f"Found {len(detections)} detection(s)")
                for i, det in enumerate(detections):
                    logger.info(f"  Detection {i+1}: class={det.get('class_name', 'unknown')}, confidence={det['confidence']:.2f}")
                
                return {
                    "found": True,
                    "detections": detections,
                    "crops": crops if return_crops else None,
                    "original_shape": image.shape[:2],
                    "face": face if face else "general"
                }
            else:
                return {
                    "found": False,
                    "detections": [],
                    "crops": [] if return_crops else None,
                    "original_shape": image.shape[:2],
                    "face": face if face else "general"
                }
        
        except Exception as e:
            logger.error(f"Detection failed: {e}")
            raise
    
    def detect_from_file(
        self,
        image_path: Path,
        return_crops: bool = False
    ) -> Dict:
        """
        Detect documents from an image file.
        
        Args:
            image_path: Path to image file.
            return_crops: Whether to return cropped document images.
        
        Returns:
            Detection results dictionary.
        """
        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError(f"Failed to load image from {image_path}")
        
        return self.detect(image, return_crops=return_crops)
    
    def visualize_detection(
        self,
        image: np.ndarray,
        detection: Dict,
        color: Tuple[int, int, int] = (0, 255, 0),
        thickness: int = 2
    ) -> np.ndarray:
        """
        Draw bounding box on image for visualization.
        
        Args:
            image: Input image.
            detection: Detection result from detect().
            color: BGR color for bounding box.
            thickness: Line thickness.
        
        Returns:
            Image with bounding box drawn.
        """
        if not detection["found"]:
            return image.copy()
        
        result_image = image.copy()
        x, y, w, h = detection["bbox"]
        confidence = detection["confidence"]
        
        # Draw rectangle
        cv2.rectangle(result_image, (x, y), (x + w, y + h), color, thickness)
        
        # Draw label
        label = f"Document: {confidence:.2f}"
        label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(
            result_image,
            (x, y - label_size[1] - 10),
            (x + label_size[0], y),
            color,
            -1
        )
        cv2.putText(
            result_image,
            label,
            (x, y - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1
        )
        
        return result_image
