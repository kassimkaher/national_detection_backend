"""
OCR module using Tesseract OCR for English and Arabic text extraction.
Handles text recognition with bounding boxes and confidence scores.
"""
import logging
from typing import Dict, List, Optional

import cv2
import numpy as np
import pytesseract
from PIL import Image

from app.core.config import settings

logger = logging.getLogger(__name__)


class DocumentOCR:
    """
    Tesseract-based document OCR engine.
    Supports English and Arabic text extraction with bounding boxes.
    """
    
    def __init__(
        self,
        languages: Optional[List[str]] = None,
        gpu: Optional[bool] = None
    ):
        """
        Initialize the OCR engine.
        
        Args:
            languages: List of language codes (e.g., ['en', 'ar']). Defaults to settings.
            gpu: Not used for Tesseract but kept for compatibility.
        """
        self.languages = languages or settings.ocr_languages_list
        self.gpu = gpu if gpu is not None else settings.ocr_gpu
        
        # Map language codes to Tesseract language names
        self.lang_map = {
            'en': 'eng',
            'ar': 'ara',
            'arabic': 'ara',
            'english': 'eng'
        }
        
        self.reader = True  # Tesseract doesn't need initialization
        self._verify_tesseract()
    
    def _verify_tesseract(self):
        """Verify Tesseract installation and available languages."""
        try:
            # Get Tesseract version
            version = pytesseract.get_tesseract_version()
            logger.info(f"Tesseract OCR version: {version}")
            
            # Get available languages
            available_langs = pytesseract.get_languages(config='')
            logger.info(f"Available Tesseract languages: {available_langs}")
            
            # Map and verify requested languages
            tesseract_langs = []
            for lang in self.languages:
                mapped = self.lang_map.get(lang, lang)
                if mapped in available_langs:
                    tesseract_langs.append(mapped)
                    logger.info(f"Language '{lang}' mapped to '{mapped}' - Available")
                else:
                    logger.warning(f"Language '{lang}' (mapped to '{mapped}') not available in Tesseract")
                    logger.warning(f"Install with: brew install tesseract-lang (Mac) or apt-get install tesseract-ocr-ara (Linux)")
            
            self.tesseract_lang_string = '+'.join(tesseract_langs) if tesseract_langs else 'eng'
            logger.info(f"Tesseract will use languages: {self.tesseract_lang_string}")
            
        except Exception as e:
            logger.error(f"Tesseract verification failed: {e}")
            logger.error("Please install Tesseract: brew install tesseract (Mac) or apt-get install tesseract-ocr (Linux)")
            raise
    
    def recognize(
        self,
        image: np.ndarray,
        language: Optional[str] = None,
        detail: int = 1
    ) -> Dict:
        """
        Perform OCR on an image using Tesseract.
        
        Args:
            image: Input image as numpy array (BGR format from OpenCV).
            language: Specific language to use (None = all loaded languages).
            detail: Level of detail (0=text only, 1=text+bbox+confidence).
        
        Returns:
            Dictionary containing:
                - text: Full extracted text
                - language: Detected/specified language
                - confidence: Average confidence score
                - blocks: List of text blocks with individual details
        """
        try:
            # Convert BGR to RGB
            if len(image.shape) == 3 and image.shape[2] == 3:
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = image
            
            # Convert to PIL Image
            pil_image = Image.fromarray(image_rgb)
            
            # Determine language string
            if language:
                lang_string = self.lang_map.get(language, language)
            else:
                lang_string = self.tesseract_lang_string
            
            # Tesseract configuration for better Arabic support
            custom_config = r'--oem 3 --psm 6'
            
            # Get detailed data with bounding boxes
            data = pytesseract.image_to_data(
                pil_image,
                lang=lang_string,
                config=custom_config,
                output_type=pytesseract.Output.DICT
            )

            # Process Tesseract results
            blocks = []
            all_text = []
            confidences = []
            
            n_boxes = len(data['text'])
            for i in range(n_boxes):
                # Filter out empty text and low confidence
                text = data['text'][i].strip()
                conf = int(data['conf'][i])
                
                if text and conf > 0:  # Only include non-empty text with valid confidence
                    x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                    
                    block = {
                        "text": text,
                        "bbox": [x, y, w, h],
                        "confidence": conf / 100.0  # Convert to 0-1 scale
                    }
                    blocks.append(block)
                    all_text.append(text)
                    confidences.append(conf / 100.0)
            
            # If no text detected, return empty result
            if not all_text:
                return {
                    "text": "",
                    "language": language or "unknown",
                    "confidence": 0.0,
                    "blocks": []
                }
            
            # Calculate average confidence
            avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0
            
            # Detect language
            detected_language = self._detect_language(all_text, language)
            
            return {
                "text": " ".join(all_text),
                "language": detected_language,
                "confidence": avg_confidence,
                "blocks": blocks
            }
        
        except pytesseract.TesseractNotFoundError:
            logger.error("Tesseract not found. Install with: brew install tesseract (Mac) or apt-get install tesseract-ocr (Linux)")
            raise
        except Exception as e:
            logger.error(f"OCR recognition failed: {e}")
            raise
    
    def _detect_language(self, text_blocks: List[str], hint: Optional[str] = None) -> str:
        """
        Detect the dominant language in text blocks.
        
        Args:
            text_blocks: List of text strings.
            hint: Language hint if provided.
        
        Returns:
            Detected language code ('en', 'ar', or 'mixed').
        """
        if hint:
            return hint
        
        if not text_blocks:
            return "unknown"
        
        # Join all text
        full_text = " ".join(text_blocks)
        
        # Count Arabic and English characters
        arabic_chars = sum(1 for c in full_text if '\u0600' <= c <= '\u06FF')
        english_chars = sum(1 for c in full_text if 'a' <= c.lower() <= 'z')
        
        if arabic_chars > english_chars:
            return "ar"
        elif english_chars > arabic_chars:
            return "en"
        else:
            return "mixed"
    
    def recognize_regions(
        self,
        image: np.ndarray,
        regions: List[List[int]],
        language: Optional[str] = None
    ) -> List[Dict]:
        """
        Perform OCR on specific regions of an image.
        
        Args:
            image: Input image.
            regions: List of bounding boxes as [x, y, w, h].
            language: Specific language to use.
        
        Returns:
            List of OCR results for each region.
        """
        results = []
        
        for region in regions:
            x, y, w, h = region
            
            # Validate region bounds
            if x < 0 or y < 0 or w <= 0 or h <= 0:
                logger.warning(f"Invalid region: {region}")
                continue
            
            # Crop region
            crop = image[y:y+h, x:x+w]
            
            # Perform OCR on crop
            result = self.recognize(crop, language=language)
            result["region"] = region
            results.append(result)
        
        return results
    
    def visualize_results(
        self,
        image: np.ndarray,
        ocr_result: Dict,
        color: tuple = (0, 255, 0),
        thickness: int = 2,
        draw_text: bool = True
    ) -> np.ndarray:
        """
        Draw OCR results on image for visualization.
        
        Args:
            image: Input image.
            ocr_result: OCR result from recognize().
            color: BGR color for bounding boxes.
            thickness: Line thickness.
            draw_text: Whether to draw text labels.
        
        Returns:
            Image with OCR results drawn.
        """
        result_image = image.copy()
        
        for block in ocr_result.get("blocks", []):
            x, y, w, h = block["bbox"]
            text = block["text"]
            confidence = block["confidence"]
            
            # Draw rectangle
            cv2.rectangle(result_image, (x, y), (x + w, y + h), color, thickness)
            
            if draw_text:
                # Draw text label with confidence
                label = f"{text} ({confidence:.2f})"
                label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                
                # Ensure label fits within image
                label_y = max(y - 5, label_size[1] + 5)
                
                cv2.putText(
                    result_image,
                    label,
                    (x, label_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    1
                )
        
        return result_image
