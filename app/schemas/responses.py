"""
Response schemas for API serialization.
Defines Pydantic models for outgoing responses.
"""
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class BoundingBox(BaseModel):
    """Bounding box coordinates."""
    x: int = Field(description="X coordinate of top-left corner")
    y: int = Field(description="Y coordinate of top-left corner")
    width: int = Field(description="Width of bounding box")
    height: int = Field(description="Height of bounding box")


class DetectionResult(BaseModel):
    """Document detection result."""
    found: bool = Field(description="Whether a document was detected")
    confidence: float = Field(description="Detection confidence score (0-1)")
    bbox: Optional[List[int]] = Field(
        default=None,
        description="Bounding box as [x, y, width, height]"
    )
    class_name: Optional[str] = Field(
        default=None,
        description="Detected class/object name"
    )
    time_ms: Optional[float] = Field(
        default=None,
        description="Detection time in milliseconds"
    )


class OCRBlock(BaseModel):
    """Individual OCR text block."""
    text: str = Field(description="Extracted text")
    bbox: List[int] = Field(description="Bounding box as [x, y, width, height]")
    confidence: float = Field(description="OCR confidence score (0-1)")


class OCRResult(BaseModel):
    """OCR recognition result."""
    text: str = Field(description="Full extracted text")
    language: str = Field(description="Detected language code")
    confidence: float = Field(description="Average confidence score (0-1)")
    blocks: List[OCRBlock] = Field(
        default_factory=list,
        description="Individual text blocks with positions"
    )
    time_ms: Optional[float] = Field(
        default=None,
        description="OCR processing time in milliseconds"
    )


class DocumentObject(BaseModel):
    """Combined document object with cropped image and OCR."""
    cropped_image: str = Field(description="Base64 encoded cropped image")
    class_name: str = Field(description="Detected class/object name")
    confidence: float = Field(description="Detection confidence score (0-1)")
    ocr_text: str = Field(description="Extracted text from OCR")
    ocr_confidence: float = Field(description="OCR average confidence score (0-1)")


class ProcessResponse(BaseModel):
    """Response model for document processing."""
    status: str = Field(
        description="Processing status: 'completed', 'no_document', or 'error'"
    )
    detection: Optional[DetectionResult] = Field(
        default=None,
        description="Document detection results"
    )
    ocr: Optional[OCRResult] = Field(
        default=None,
        description="OCR results (if detect_only=false)"
    )
    document_objects: List[DocumentObject] = Field(
        default_factory=list,
        description="List of detected document objects with images and OCR"
    )
    processing_time_ms: float = Field(
        description="Total processing time in milliseconds"
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if status='error'"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "completed",
                "detection": {
                    "found": True,
                    "confidence": 0.95,
                    "bbox": [120, 80, 800, 600],
                    "time_ms": 45.2
                },
                "ocr": {
                    "text": "Extracted document text here",
                    "language": "en",
                    "confidence": 0.89,
                    "blocks": [
                        {
                            "text": "Text block 1",
                            "bbox": [130, 90, 400, 50],
                            "confidence": 0.92
                        }
                    ],
                    "time_ms": 320.5
                },
                "processing_time_ms": 450.8
            }
        }


class AsyncJobResponse(BaseModel):
    """Response for async job submission."""
    job_id: str = Field(description="Unique job identifier")
    status: str = Field(description="Job status: 'pending', 'processing', 'completed', 'failed'")
    status_url: str = Field(description="URL to check job status")
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "pending",
                "status_url": "/api/v1/status/123e4567-e89b-12d3-a456-426614174000"
            }
        }


class JobStatusResponse(BaseModel):
    """Response for job status query."""
    job_id: str = Field(description="Unique job identifier")
    status: str = Field(description="Job status")
    result: Optional[ProcessResponse] = Field(
        default=None,
        description="Processing result (if completed)"
    )
    created_at: Optional[datetime] = Field(
        default=None,
        description="Job creation timestamp"
    )
    completed_at: Optional[datetime] = Field(
        default=None,
        description="Job completion timestamp"
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if failed"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "status": "completed",
                "result": {
                    "status": "completed",
                    "detection": {"found": True, "confidence": 0.95},
                    "ocr": {"text": "Extracted text", "language": "en"},
                    "processing_time_ms": 450.8
                },
                "created_at": "2025-12-18T10:30:00Z",
                "completed_at": "2025-12-18T10:30:02Z"
            }
        }


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(description="Service status")
    version: str = Field(description="API version")
    models_loaded: dict = Field(description="Status of AI models")
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "version": "0.1.0",
                "models_loaded": {
                    "detector": True,
                    "ocr": True
                }
            }
        }
