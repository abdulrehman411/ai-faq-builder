"""Pydantic v2 data models for the FAQ builder."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, computed_field
from enum import Enum


class Style(str, Enum):
    """Answer style options."""
    CONCISE = "concise"
    FRIENDLY = "friendly"
    TECHNICAL = "technical"


class IngestSpec(BaseModel):
    """Input specification for FAQ generation."""
    
    domain_url: Optional[str] = Field(None, description="Domain URL to crawl")
    file_urls: List[str] = Field(default_factory=list, description="File URLs or paths")
    max_pages: int = Field(default=5, ge=1, le=10, description="Maximum pages to crawl")
    max_faqs: int = Field(default=20, ge=5, le=50, description="Maximum FAQs to generate")
    style: Style = Field(default=Style.CONCISE, description="Answer style")
    
    @field_validator("domain_url")
    @classmethod
    def validate_domain_url(cls, v: Optional[str]) -> Optional[str]:
        """Validate domain URL format."""
        if v is None or v == "":
            return None
        if not v.startswith(("http://", "https://")):
            raise ValueError("domain_url must start with http:// or https://")
        return v
    
    @computed_field
    @property
    def has_input(self) -> bool:
        """Check if input is provided."""
        return bool(self.domain_url) or bool(self.file_urls)


class ChunkMeta(BaseModel):
    """Metadata for a text chunk."""
    
    id: str = Field(..., description="Unique chunk ID")
    source: str = Field(..., description="Source URL or file path")
    text: str = Field(..., description="Chunk text content")
    chunk_index: int = Field(default=0, description="Chunk index in source")
    page_number: Optional[int] = Field(None, description="Page number if applicable")
    metadata: dict = Field(default_factory=dict, description="Additional metadata")


class QuestionCandidate(BaseModel):
    """Candidate question for FAQ generation."""
    
    text: str = Field(..., description="Question text")
    score: float = Field(..., ge=0.0, le=1.0, description="Quality score")
    source_ids: List[str] = Field(default_factory=list, description="Related chunk IDs")
    question_type: Optional[str] = Field(None, description="Type: how-to, what-is, troubleshooting")
    novelty_score: float = Field(default=0.0, ge=0.0, le=1.0)


class FAQItem(BaseModel):
    """A single FAQ item with answer and citations."""
    
    question: str = Field(..., description="FAQ question")
    answer_md: str = Field(..., description="Answer in Markdown with citations")
    citations: List[str] = Field(default_factory=list, description="Source URLs")
    sources: List[str] = Field(default_factory=list, description="Chunk IDs used")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    question_type: Optional[str] = Field(None, description="Question type")
    
    @field_validator("answer_md")
    @classmethod
    def validate_answer_length(cls, v: str) -> str:
        """Validate and truncate answer length."""
        max_length = 1200
        if len(v) > max_length:
            return v[:max_length] + "..."
        return v


class FAQPackage(BaseModel):
    """Complete FAQ package with metadata."""
    
    faqs: List[FAQItem] = Field(..., description="List of FAQ items")
    total_sources: int = Field(..., ge=0, description="Total number of sources")
    build_notes: str = Field(default="", description="Build process notes")
    generated_at: datetime = Field(default_factory=datetime.now)
    style: Style = Field(..., description="Answer style used")
    build_time_seconds: Optional[float] = Field(None, description="Build duration")
    
    @computed_field
    @property
    def faq_count(self) -> int:
        """Get FAQ count."""
        return len(self.faqs)
    
    @computed_field
    @property
    def average_confidence(self) -> float:
        """Calculate average confidence score."""
        if not self.faqs:
            return 0.0
        return sum(faq.confidence for faq in self.faqs) / len(self.faqs)


class BuildProgress(BaseModel):
    """Real-time build progress updates."""
    
    stage: str = Field(..., description="Current stage")
    progress: float = Field(..., ge=0.0, le=1.0, description="Progress 0-1")
    message: str = Field(..., description="Status message")
    details: dict = Field(default_factory=dict, description="Additional details")
    timestamp: datetime = Field(default_factory=datetime.now)


class BuildRequest(BaseModel):
    """API request model."""
    
    spec: IngestSpec = Field(..., description="Ingestion specification")


class BuildResponse(BaseModel):
    """API response model."""
    
    success: bool = Field(..., description="Build success status")
    package: Optional[FAQPackage] = Field(None, description="FAQ package if successful")
    error: Optional[str] = Field(None, description="Error message if failed")
    job_id: Optional[str] = Field(None, description="Job ID for async operations")

