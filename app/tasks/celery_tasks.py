"""
Celery tasks for asynchronous document processing.
Handles background processing with Redis as broker and result backend.
"""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import redis
from celery import Celery

from app.core.config import settings
from app.core.pipeline import DocumentProcessingPipeline

logger = logging.getLogger(__name__)

# Initialize Celery app
celery_app = Celery(
    "document_processing",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes max
    task_soft_time_limit=240,  # 4 minutes soft limit
    worker_prefetch_multiplier=1,  # Process one task at a time per worker
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks (memory management)
)

# Initialize Redis client
redis_client = redis.Redis(
    host=settings.redis_host,
    port=settings.redis_port,
    db=settings.redis_db,
    decode_responses=True
)

# Global pipeline instance (initialized per worker)
_worker_pipeline: Optional[DocumentProcessingPipeline] = None


def get_worker_pipeline() -> DocumentProcessingPipeline:
    """
    Get or create pipeline instance for worker.
    Models are loaded once per worker process.
    """
    global _worker_pipeline
    if _worker_pipeline is None:
        logger.info("Initializing pipeline for Celery worker")
        _worker_pipeline = DocumentProcessingPipeline()
    return _worker_pipeline


@celery_app.task(name="process_document_task", bind=True)
def process_document_task(
    self,
    image_path: str,
    job_id: str,
    language: Optional[str] = None,
    detect_only: bool = False,
    face: Optional[str] = None
):
    """
    Celery task for processing document images.
    
    Args:
        self: Celery task instance (bind=True).
        image_path: Path to uploaded image file.
        job_id: Unique job identifier.
        language: Language hint for OCR.
        detect_only: If true, skip OCR.
        face: National ID face to detect ('front', 'back', or None).
    
    Returns:
        Processing result dictionary.
    """
    temp_path = Path(image_path)
    
    try:
        # Update job status to processing
        job_data = {
            "status": "processing",
            "job_id": job_id,
            "created_at": datetime.utcnow().isoformat(),
            "task_id": self.request.id
        }
        redis_client.set(f"job:{job_id}", json.dumps(job_data), ex=3600)  # 1 hour TTL
        
        logger.info(f"Processing job {job_id} from {image_path}")
        
        # Load image
        image = cv2.imread(image_path)
        if image is None:
            raise ValueError(f"Failed to load image from {image_path}")
        
        # Get pipeline and process
        pipeline = get_worker_pipeline()
        result = pipeline.process(
            image,
            language=language,
            detect_only=detect_only,
            face=face
        )
        
        # Update job status to completed
        job_data.update({
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
            "result": result
        })
        redis_client.set(f"job:{job_id}", json.dumps(job_data), ex=3600)
        
        logger.info(f"Job {job_id} completed successfully")
        
        return result
    
    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}", exc_info=True)
        
        # Update job status to failed
        job_data = {
            "status": "failed",
            "job_id": job_id,
            "error": str(e),
            "completed_at": datetime.utcnow().isoformat()
        }
        redis_client.set(f"job:{job_id}", json.dumps(job_data), ex=3600)
        
        raise
    
    finally:
        # Cleanup temp file
        if temp_path.exists():
            try:
                os.remove(temp_path)
                logger.info(f"Cleaned up temp file: {temp_path}")
            except Exception as e:
                logger.warning(f"Failed to delete temp file {temp_path}: {e}")


@celery_app.task(name="cleanup_old_jobs")
def cleanup_old_jobs():
    """
    Periodic task to cleanup old job records from Redis.
    Can be scheduled using Celery Beat.
    """
    try:
        # Scan for job keys
        cursor = 0
        deleted_count = 0
        
        while True:
            cursor, keys = redis_client.scan(cursor, match="job:*", count=100)
            
            for key in keys:
                # Check TTL - Redis auto-deletes expired keys, but double-check
                ttl = redis_client.ttl(key)
                if ttl == -1:  # No expiration set
                    redis_client.expire(key, 3600)  # Set 1 hour expiration
                    deleted_count += 1
            
            if cursor == 0:
                break
        
        logger.info(f"Cleanup completed: {deleted_count} jobs processed")
        return {"cleaned": deleted_count}
    
    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        raise


# Celery Beat schedule for periodic tasks (optional)
celery_app.conf.beat_schedule = {
    "cleanup-jobs-every-hour": {
        "task": "cleanup_old_jobs",
        "schedule": 3600.0,  # Every hour
    },
}
