"""Tests for export modules."""

import pytest
from datetime import datetime
from app.export import export_markdown, export_html, export_json, export_csv
from app.schemas import FAQPackage, FAQItem, Style


@pytest.fixture
def sample_package():
    """Sample FAQ package for testing."""
    return FAQPackage(
        faqs=[
            FAQItem(
                question="What is AI?",
                answer_md="AI stands for Artificial Intelligence [1].",
                citations=["https://example.com/ai"],
                sources=["chunk_1"],
                confidence=0.9
            ),
            FAQItem(
                question="How does it work?",
                answer_md="It works by processing data [1], [2].",
                citations=["https://example.com/how", "https://example.com/data"],
                sources=["chunk_2", "chunk_3"],
                confidence=0.85
            )
        ],
        total_sources=2,
        build_notes="Test build",
        style=Style.CONCISE
    )


def test_export_markdown(sample_package):
    """Test Markdown export."""
    content = export_markdown(sample_package)
    
    assert "# Frequently Asked Questions" in content
    assert "What is AI?" in content
    assert "AI stands for" in content
    assert "[1]" in content


def test_export_html(sample_package):
    """Test HTML export."""
    content = export_html(sample_package)
    
    assert "<!DOCTYPE html>" in content
    assert "What is AI?" in content
    assert "ai-faq-container" in content
    assert "details" in content


def test_export_json(sample_package):
    """Test JSON export."""
    content = export_json(sample_package)
    
    import json
    data = json.loads(content)
    
    assert "metadata" in data
    assert "faqs" in data
    assert len(data["faqs"]) == 2
    assert data["faqs"][0]["question"] == "What is AI?"


def test_export_csv(sample_package):
    """Test CSV export."""
    content = export_csv(sample_package)
    
    assert "Question" in content
    assert "What is AI?" in content
    assert "," in content  # CSV delimiter

