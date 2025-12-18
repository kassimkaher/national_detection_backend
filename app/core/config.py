"""
Core configuration module using Pydantic settings.
Loads environment variables and provides app-wide configuration.
"""
from pathlib import Path
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # API Configuration
    api_host: str = Field(default="0.0.0.0", description="API host")
    api_port: int = Field(default=8000, description="API port")
    api_workers: int = Field(default=4, description="Number of workers")
    debug: bool = Field(default=False, description="Debug mode")
    
    # CORS
    allowed_origins: str = Field(
        default="http://localhost:3000,http://localhost:8080",
        description="Comma-separated list of allowed origins"
    )
    
    @property
    def cors_origins(self) -> List[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.allowed_origins.split(",")]
    
    # File Upload
    max_file_size_mb: int = Field(default=10, description="Max file size in MB")
    temp_dir: Path = Field(default=Path("/tmp/uploads"), description="Temp directory for uploads")
    crops_dir: Path = Field(default=Path("./uploads/crops"), description="Directory for cropped images")
    allowed_extensions: str = Field(default="jpg,jpeg,png", description="Allowed file extensions")
    
    @property
    def max_file_size_bytes(self) -> int:
        """Convert MB to bytes."""
        return self.max_file_size_mb * 1024 * 1024
    
    @property
    def allowed_extensions_list(self) -> List[str]:
        """Parse allowed extensions from comma-separated string."""
        return [ext.strip().lower() for ext in self.allowed_extensions.split(",")]
    
    # AI Models
    device: str = Field(default="cuda", description="Device for inference: cuda, cpu, or mps")
    yolo_model_path: Path = Field(
        default=Path("./weights/yolov8m.pt"),
        description="Path to YOLOv8 model weights (general)"
    )
    yolo_front_model_path: Path = Field(
        default=Path("./weights/refugee_front.pt"),
        description="Path to YOLOv8 model for refugee front ID detection"
    )
    yolo_back_model_path: Path = Field(
        default=Path("./weights/refugee_back.pt"),
        description="Path to YOLOv8 model for refugee back ID detection"
    )
    yolo_national_front_model_path: Path = Field(
        default=Path("./weights/national_front.pt"),
        description="Path to YOLOv8 model for national front ID detection"
    )
    yolo_national_back_model_path: Path = Field(
        default=Path("./weights/national_back.pt"),
        description="Path to YOLOv8 model for national back ID detection"
    )
    yolo_confidence_threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence threshold for detections"
    )
    ocr_languages: str = Field(default="en,ar", description="OCR languages (comma-separated)")
    ocr_gpu: bool = Field(default=True, description="Use GPU for OCR")
    
    # Class-specific language mapping
    refugee_english_classes: str = Field(
        default="number,document_number,expire_date,family_number",
        description="Refugee card classes that use English OCR (comma-separated)"
    )
    national_english_classes: str = Field(
        default="number",
        description="National card classes that use English OCR (comma-separated)"
    )
    
    @property
    def ocr_languages_list(self) -> List[str]:
        """Parse OCR languages from comma-separated string."""
        return [lang.strip().lower() for lang in self.ocr_languages.split(",")]
    
    @property
    def refugee_english_classes_list(self) -> List[str]:
        """Parse refugee English classes from comma-separated string."""
        return [cls.strip().lower() for cls in self.refugee_english_classes.split(",")]
    
    @property
    def national_english_classes_list(self) -> List[str]:
        """Parse national English classes from comma-separated string."""
        return [cls.strip().lower() for cls in self.national_english_classes.split(",")]
    
    # Celery & Redis
    celery_broker_url: str = Field(
        default="redis://localhost:6379/0",
        description="Celery broker URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/0",
        description="Celery result backend"
    )
    redis_host: str = Field(default="localhost", description="Redis host")
    redis_port: int = Field(default=6379, description="Redis port")
    redis_db: int = Field(default=0, description="Redis database number")
    
    # Security
    secret_key: str = Field(
        default="change-this-secret-key-in-production",
        description="Secret key for JWT"
    )
    algorithm: str = Field(default="HS256", description="JWT algorithm")
    access_token_expire_minutes: int = Field(
        default=30,
        description="Access token expiration in minutes"
    )
    
    # Logging
    log_level: str = Field(default="INFO", description="Logging level")
    
    # Paths
    @property
    def base_dir(self) -> Path:
        """Get base directory of the project."""
        return Path(__file__).resolve().parent.parent.parent
    
    @property
    def weights_dir(self) -> Path:
        """Get weights directory."""
        return self.base_dir / "weights"
    
    def ensure_directories(self):
        """Create necessary directories if they don't exist."""
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.weights_dir.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()

# Ensure required directories exist
settings.ensure_directories()
