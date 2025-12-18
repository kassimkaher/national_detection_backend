"""
Request schemas for API validation.
Defines Pydantic models for incoming requests.
"""
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class LanguageEnum(str, Enum):
    """Supported OCR languages."""
    ENGLISH = "en"
    ARABIC = "ar"
    BOTH = "both"


class IDFaceEnum(str, Enum):
    """National ID face selection."""
    FRONT = "front"
    BACK = "back"
    GENERAL = "general"


class CardTypeEnum(str, Enum):
    """Card type selection."""
    REFUGEE = "refugee"
    NATIONAL = "national"
    GENERAL = "general"


class ProcessRequest(BaseModel):
    """Request model for document processing."""
    
    language: LanguageEnum = Field(
        default=LanguageEnum.BOTH,
        description="Language for OCR: 'en', 'ar', or 'both'"
    )
    detect_only: bool = Field(
        default=False,
        description="If true, only perform detection without OCR"
    )
    face: IDFaceEnum = Field(
        default=IDFaceEnum.GENERAL,
        description="National ID face: 'front', 'back', or 'general'"
    )
    card_type: CardTypeEnum = Field(
        default=CardTypeEnum.GENERAL,
        description="Card type: 'refugee', 'national', or 'general'"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "language": "both",
                "detect_only": False
            }
        }
