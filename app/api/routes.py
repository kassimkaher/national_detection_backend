"""
API routes for document processing.
Handles synchronous and asynchronous processing endpoints.
"""
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
import cv2
import numpy as np
from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.pipeline import get_pipeline
from app.schemas.responses import (
    AsyncJobResponse,
    HealthResponse,
    JobStatusResponse,
    ProcessResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# Dependency to get pipeline instance
def get_processing_pipeline():
    """Dependency for pipeline injection."""
    return get_pipeline()


async def save_upload_file(upload_file: UploadFile) -> Path:
    """
    Save uploaded file to temporary directory.
    
    Args:
        upload_file: FastAPI UploadFile object.
    
    Returns:
        Path to saved file.
    
    Raises:
        HTTPException: If file validation or saving fails.
    """
    # Validate file extension
    file_ext = upload_file.filename.split(".")[-1].lower() if upload_file.filename else ""
    if file_ext not in settings.allowed_extensions_list:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed: {', '.join(settings.allowed_extensions_list)}"
        )
    
    # Generate unique filename
    file_id = uuid.uuid4().hex
    temp_path = settings.temp_dir / f"{file_id}.{file_ext}"
    
    # Save file
    try:
        async with aiofiles.open(temp_path, "wb") as f:
            content = await upload_file.read()
            
            # Check file size
            if len(content) > settings.max_file_size_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File too large. Max size: {settings.max_file_size_mb}MB"
                )
            
            await f.write(content)
        
        return temp_path
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save upload file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded file"
        )


@router.get("/crops/{filename}")
async def get_cropped_image(filename: str):
    """
    Serve a cropped image file.
    
    Args:
        filename: Name of the cropped image file.
    
    Returns:
        The image file.
    """
    file_path = settings.crops_dir / filename
    
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found"
        )
    
    return FileResponse(
        path=str(file_path),
        media_type="image/jpeg",
        filename=filename
    )


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    Returns service status and model availability.
    """
    try:
        pipeline = get_processing_pipeline()
        
        models_status = {
            "detector": pipeline.detector is not None and pipeline.detector.model is not None,
            "ocr": pipeline.ocr_engine is not None and pipeline.ocr_engine.reader is not None
        }
        
        return HealthResponse(
            status="healthy",
            version="0.1.0",
            models_loaded=models_status
        )
    
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            version="0.1.0",
            models_loaded={"detector": False, "ocr": False}
        )


@router.delete("/crops")
async def clear_crops_folder():
    """
    Clear all files in the crops folder.
    Use this to clean up old cropped images.
    
    Returns:
        Message with number of files deleted.
    """
    try:
        crops_dir = settings.crops_dir
        
        if not crops_dir.exists():
            return {
                "status": "success",
                "message": "Crops folder does not exist",
                "files_deleted": 0
            }
        
        # Count and delete all files in crops directory
        files_deleted = 0
        for file_path in crops_dir.glob("*"):
            if file_path.is_file():
                file_path.unlink()
                files_deleted += 1
        
        logger.info(f"Cleared {files_deleted} file(s) from crops folder")
        
        return {
            "status": "success",
            "message": f"Successfully deleted {files_deleted} file(s)",
            "files_deleted": files_deleted
        }
    
    except Exception as e:
        logger.error(f"Failed to clear crops folder: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear crops folder: {str(e)}"
        )


@router.post("/process-sync", response_model=ProcessResponse)
async def process_document_sync(
    image: UploadFile = File(..., description="Document image file"),
    detect_only: bool = Form(default=False, description="Only detect, skip OCR"),
    face: str = Form(default="general", description="ID face: 'front', 'back', or 'general'"),
    card_type: str = Form(default="general", description="Card type: 'refugee', 'national', or 'general'")
):
    """
    Synchronous document processing endpoint.
    
    Processes the image immediately and returns results.
    Best for small files (<2MB) and quick responses (<5s).
    
    Args:
        image: Uploaded image file (JPEG, PNG).
        language: Language for OCR ('en', 'ar', or 'both').
        detect_only: If true, only perform detection.
    
    Returns:
        ProcessResponse with detection and OCR results.
    """
    temp_path = None
    
    try:
        # Save uploaded file
        temp_path = await save_upload_file(image)
        logger.info(f"Processing file: {temp_path}")
        
        # Load image
        img = cv2.imread(str(temp_path))
        if img is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted image file"
            )
        
        # Validate face parameter
        face_param = None if face == "general" else face
        if face_param and face_param not in ["front", "back"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Face must be 'front', 'back', or 'general'"
            )
        
        # Validate card_type parameter
        card_type_param = None if card_type == "general" else card_type
        if card_type_param and card_type_param not in ["refugee", "national"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Card type must be 'refugee', 'national', or 'general'"
            )
        
        # Process through pipeline
        pipeline = get_processing_pipeline()
        result = pipeline.process(
            img,
            detect_only=detect_only,
            face=face_param,
            card_type=card_type_param
        )
        
        # Build list of document objects, keeping only highest confidence per class
        class_objects = {}  # Dictionary to track best object per class
        
        if result.get("document_objects_data"):
            for obj_data in result["document_objects_data"]:
                detection = obj_data["detection"]
                ocr = obj_data["ocr"]
                class_name = detection.get("class_name", "unknown")
                confidence = detection["confidence"]
                
                # Only keep this object if it's the first or has higher confidence than existing
                if class_name not in class_objects or confidence > class_objects[class_name]["confidence"]:
                    # Build URL for cropped image
                    crop_url = f"/api/v1/crops/{obj_data['crop_filename']}"
                    
                    class_objects[class_name] = {
                        "cropped_image": crop_url,
                        "class_name": class_name,
                        "confidence": confidence,
                        "ocr_text": ocr["text"],
                        "ocr_confidence": ocr["confidence"]
                    }
        
        # Convert dictionary to list and sort by confidence
        document_objects = sorted(class_objects.values(), key=lambda x: x["confidence"], reverse=True)
        
        # Return clean response with all detected objects
        return ProcessResponse(
            status=result["status"],
            document_objects=document_objects,
            processing_time_ms=result["processing_time_ms"]
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Processing failed: {str(e)}"
        )
    
    finally:
        # Cleanup temp file
        if temp_path and temp_path.exists():
            try:
                os.remove(temp_path)
            except Exception as e:
                logger.warning(f"Failed to delete temp file {temp_path}: {e}")


@router.post("/process-async", response_model=AsyncJobResponse)
async def process_document_async(
    image: UploadFile = File(..., description="Document image file"),
    language: str = Form(default="both", description="OCR language: 'en', 'ar', or 'both'"),
    detect_only: bool = Form(default=False, description="Only detect, skip OCR"),
    face: str = Form(default="general", description="ID face: 'front', 'back', or 'general'")
):
    """
    Asynchronous document processing endpoint.
    
    Submits processing job to queue and returns job ID.
    Best for large files or when immediate response is not required.
    
    Args:
        image: Uploaded image file (JPEG, PNG).
        language: Language for OCR ('en', 'ar', or 'both').
        detect_only: If true, only perform detection.
    
    Returns:
        AsyncJobResponse with job ID and status URL.
    """
    temp_path = None
    
    try:
        # Save uploaded file
        temp_path = await save_upload_file(image)
        logger.info(f"File saved for async processing: {temp_path}")
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Import Celery task (lazy import to avoid circular dependency)
        from app.tasks.celery_tasks import process_document_task
        
        # Submit task to Celery
        task = process_document_task.delay(
            str(temp_path),
            job_id,
            language if language != "both" else None,
            detect_only,
            face if face != "general" else None
        )
        
        logger.info(f"Job {job_id} submitted to queue with task ID {task.id}")
        
        return AsyncJobResponse(
            job_id=job_id,
            status="pending",
            status_url=f"/api/v1/status/{job_id}"
        )
    
    except Exception as e:
        logger.error(f"Failed to submit async job: {e}", exc_info=True)
        
        # Cleanup temp file on error
        if temp_path and temp_path.exists():
            try:
                os.remove(temp_path)
            except:
                pass
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to submit job: {str(e)}"
        )


@router.get("/status/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """
    Get status of async processing job.
    
    Args:
        job_id: Unique job identifier.
    
    Returns:
        JobStatusResponse with job status and results (if completed).
    """
    try:
        # Import Redis client
        import redis
        import json
        
        # Connect to Redis
        r = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True
        )
        
        # Get job data from Redis
        job_data = r.get(f"job:{job_id}")
        
        if not job_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job {job_id} not found"
            )
        
        # Parse job data
        job_info = json.loads(job_data)
        
        response = JobStatusResponse(
            job_id=job_id,
            status=job_info.get("status", "unknown"),
            created_at=job_info.get("created_at"),
            completed_at=job_info.get("completed_at"),
            error=job_info.get("error")
        )
        
        # Add result if completed
        if job_info.get("status") == "completed" and "result" in job_info:
            response.result = ProcessResponse(**job_info["result"])
        
        return response
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get job status: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve job status: {str(e)}"
        )
