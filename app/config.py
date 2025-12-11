"""Configuration management with environment variables."""

import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator


class Settings(BaseSettings):
    """Application settings with validation."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Google Gemini Configuration
    google_api_key: str = Field(
        default="AIzaSyBp7KPk6AfM6puYgtabJ4tiAahG-frGvZY",
        description="Google API key for Gemini"
    )
    gemini_model: str = Field(default="gemini-1.5-flash", description="Gemini model for chat (gemini-1.5-flash or gemini-1.5-pro)")
    gemini_embedding_model: str = Field(
        default="models/embedding-001",
        description="Google embedding model (e.g., models/embedding-001)"
    )
    gemini_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    gemini_max_tokens: int = Field(default=2000, ge=1, le=8192)
    
    # Application Configuration
    max_pages: int = Field(default=5, ge=1, le=10)
    max_faqs: int = Field(default=20, ge=5, le=50)
    chunk_size: int = Field(default=1000, ge=200, le=2000)
    chunk_overlap: int = Field(default=200, ge=0, le=500)
    retrieval_k: int = Field(default=4, ge=1, le=10)
    
    # ChromaDB Configuration
    chroma_persist_dir: str = Field(default="./chroma_db")
    chroma_collection_name: str = Field(default="faq_builder")
    
    # Cache Configuration
    cache_enabled: bool = Field(default=True)
    cache_dir: str = Field(default="./cache")
    embedding_cache_ttl: int = Field(default=86400, ge=0)  # 24 hours
    
    # Rate Limiting (optimized for Google Gemini API)
    # Google Gemini free tier: 15 RPM, paid: 60 RPM
    # Adjust based on your API tier
    rate_limit_requests: int = Field(default=15, ge=1, description="Requests per window (15 for free tier, 60 for paid)")
    rate_limit_window: int = Field(default=60, ge=1, description="Rate limit window in seconds")
    
    # Server Configuration
    port: int = Field(default=8000, ge=1, le=65535)
    host: str = Field(default="0.0.0.0")
    log_level: str = Field(default="INFO")
    
    # Feature Flags
    enable_clustering: bool = Field(default=True)
    enable_reranking: bool = Field(default=False)
    enable_streaming: bool = Field(default=False)
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if v.upper() not in valid_levels:
            raise ValueError(f"log_level must be one of {valid_levels}")
        return v.upper()
    
    @field_validator("google_api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        """Validate API key format."""
        if not v or v == "your_google_api_key_here":
            # Allow placeholder during import, will fail when actually used
            return "your_google_api_key_here"
        # Google API keys don't have a specific prefix, so we just check it's not empty
        if len(v) < 10:
            raise ValueError("GOOGLE_API_KEY appears to be invalid (too short)")
        return v


# Global settings instance
settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings instance."""
    global settings
    if settings is None:
        settings = Settings()
    return settings

