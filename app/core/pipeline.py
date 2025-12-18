"""
Processing pipeline that chains document detection and OCR.
Handles the complete flow from image input to extracted text.
"""
import base64
import logging
import time
from pathlib import Path
from typing import Dict, Optional

import cv2
import numpy as np

from app.core.config import settings
from app.models.detection import DocumentDetector
from app.models.ocr import DocumentOCR

logger = logging.getLogger(__name__)


class DocumentProcessingPipeline:
    """
    End-to-end pipeline for document detection and OCR.
    Combines YOLOv8 detection with EasyOCR recognition.
    """
    
    def __init__(
        self,
        detector: Optional[DocumentDetector] = None,
        ocr_engine: Optional[DocumentOCR] = None
    ):
        """
        Initialize the processing pipeline.
        
        Args:
            detector: DocumentDetector instance. Creates new if None.
            ocr_engine: DocumentOCR instance. Creates new if None.
        """
        self.detector = detector or DocumentDetector()
        self.ocr_engine = ocr_engine or DocumentOCR()
        logger.info("Document processing pipeline initialized")
    
    def process(
        self,
        image: np.ndarray,
        detect_only: bool = False,
        return_visualization: bool = False,
        face: Optional[str] = None,
        card_type: Optional[str] = None
    ) -> Dict:
        """
        Process an image through detection and OCR pipeline.
        
        Args:
            image: Input image as numpy array (BGR format).
            detect_only: If True, skip OCR and only perform detection.
            return_visualization: If True, return annotated image.
            face: National ID face to detect ('front', 'back', or None).
            card_type: Card type to detect ('refugee', 'national', or None).
        
        Returns:
            Dictionary containing:
                - status: 'completed', 'no_document', or 'error'
                - detection: Detection results
                - ocr: OCR results (if detect_only=False)
                - processing_time_ms: Total processing time in milliseconds
                - visualization: Annotated image (if return_visualization=True)
        """
        start_time = time.time()
        result = {
            "status": "processing",
            "detection": None,
            "ocr": None,
            "processing_time_ms": 0
        }
        
        try:
            # Step 1: Detect document with specified card type and face
            card_info = f"{card_type} " if card_type else ""
            face_info = f"{face} " if face else ""
            logger.info(f"Starting document detection ({card_info}{face_info}card)")
            detection_start = time.time()
            detection_result = self.detector.detect(image, return_crops=True, face=face, card_type=card_type)
            detection_time = (time.time() - detection_start) * 1000
            logger.info(f"Detection completed in {detection_time:.2f}ms")
            
            # Store all detections
            result["all_detections"] = detection_result.get("detections", [])
            result["crops"] = detection_result.get("crops", [])
            
            # If no document found, return early
            if not detection_result["found"]:
                result["status"] = "no_document"
                result["processing_time_ms"] = (time.time() - start_time) * 1000
                return result
            
            # If detect_only mode, skip OCR
            if detect_only:
                result["status"] = "completed"
                result["processing_time_ms"] = (time.time() - start_time) * 1000
                return result
            
            # Step 2 & 3: Process OCR for all detected objects
            logger.info(f"Processing OCR for {len(result['all_detections'])} object(s)")
            ocr_start = time.time()
            
            result["document_objects_data"] = []
            crops = result["crops"]
            
            for idx, detection in enumerate(result["all_detections"]):
                if idx < len(crops):
                    document_crop = crops[idx]
                    
                    # Save cropped image to disk
                    import uuid
                    crop_filename = f"{uuid.uuid4().hex}_{detection.get('class_name', 'object')}.jpg"
                    crop_path = settings.crops_dir / crop_filename
                    cv2.imwrite(str(crop_path), document_crop)
                    
                    # Determine OCR language automatically based on class name and card type
                    class_name = detection.get('class_name', '').lower()
                    
                    # Use English for specific numeric/date classes, Arabic for everything else
                    if card_type == 'refugee' and class_name in settings.refugee_english_classes_list:
                        ocr_language = 'en'
                        logger.info(f"Auto-selected English OCR for refugee class '{class_name}'")
                    elif card_type == 'national' and class_name in settings.national_english_classes_list:
                        ocr_language = 'en'
                        logger.info(f"Auto-selected English OCR for national class '{class_name}'")
                    else:
                        # Default to Arabic for text fields (names, addresses, etc.)
                        ocr_language = 'ar'
                        logger.info(f"Auto-selected Arabic OCR for class '{class_name}'")
                    
                    # Perform OCR on this crop with auto-selected language
                    ocr_result = self.ocr_engine.recognize(document_crop, language=ocr_language)
                    
                    # Store combined data with file path
                    result["document_objects_data"].append({
                        "crop_filename": crop_filename,
                        "detection": detection,
                        "ocr": ocr_result
                    })
            
            ocr_time = (time.time() - ocr_start) * 1000
            logger.info(f"OCR completed for all objects in {ocr_time:.2f}ms")
            
            # Success
            result["status"] = "completed"
            result["processing_time_ms"] = (time.time() - start_time) * 1000
            
            # Generate visualization if requested
            if return_visualization:
                vis_image = self.detector.visualize_detection(image, detection_result)
                # Note: OCR visualization is on crop, not original image
                result["visualization"] = vis_image
            
            logger.info(
                f"Pipeline completed successfully in {result['processing_time_ms']:.2f}ms"
            )
            
        except Exception as e:
            logger.error(f"Pipeline processing failed: {e}", exc_info=True)
            result["status"] = "error"
            result["error"] = str(e)
            result["processing_time_ms"] = (time.time() - start_time) * 1000
        
        return result
    
    def process_from_file(
        self,
        image_path: Path,
        detect_only: bool = False,
        return_visualization: bool = False,
        face: Optional[str] = None,
        card_type: Optional[str] = None
    ) -> Dict:
        """
        Process an image file through the pipeline.
        
        Args:
            image_path: Path to image file.
            language: Language hint for OCR.
            detect_only: If True, skip OCR.
            return_visualization: If True, return annotated image.
        
        Returns:
            Processing results dictionary.
        """
        try:
            image = cv2.imread(str(image_path))
            if image is None:
                raise ValueError(f"Failed to load image from {image_path}")
            
            return self.process(
                image,
                detect_only=detect_only,
                return_visualization=return_visualization,
                face=face,
                card_type=card_type
            )
        
        except Exception as e:
            logger.error(f"Failed to process file {image_path}: {e}")
            return {
                "status": "error",
                "error": str(e),
                "detection": None,
                "ocr": None,
                "processing_time_ms": 0
            }
    
    def process_batch(
        self,
        images: list,
        language: Optional[str] = None,
        detect_only: bool = False
    ) -> list:
        """
        Process multiple images in batch.
        
        Args:
            images: List of image arrays or file paths.
            language: Language hint for OCR.
            detect_only: If True, skip OCR.
        
        Returns:
            List of processing results.
        """
        results = []
        
        for i, image_input in enumerate(images):
            logger.info(f"Processing image {i+1}/{len(images)}")
            
            # Handle both array and file path inputs
            if isinstance(image_input, (str, Path)):
                result = self.process_from_file(
                    Path(image_input),
                    language=language,
                    detect_only=detect_only
                )
            else:
                result = self.process(
                    image_input,
                    language=language,
                    detect_only=detect_only
                )
            
            results.append(result)
        
        return results


# Global pipeline instance (lazy loaded)
_pipeline: Optional[DocumentProcessingPipeline] = None


def get_pipeline() -> DocumentProcessingPipeline:
    """
    Get or create global pipeline instance.
    Useful for dependency injection in FastAPI.
    """
    global _pipeline
    if _pipeline is None:
        _pipeline = DocumentProcessingPipeline()
    return _pipeline
