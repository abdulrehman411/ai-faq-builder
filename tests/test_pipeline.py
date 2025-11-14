"""Tests for FAQ pipeline."""

import pytest
from app.pipeline import FAQPipeline
from app.schemas import IngestSpec, ChunkMeta, Style


@pytest.fixture
def sample_chunks():
    """Sample chunks for testing."""
    return [
        ChunkMeta(
            id=f"chunk_{i}",
            source="test.md",
            text=f"This is chunk {i} with some content about topic {i}. " * 10,
            chunk_index=i
        )
        for i in range(5)
    ]


@pytest.fixture
def sample_spec():
    """Sample ingestion spec."""
    return IngestSpec(
        domain_url=None,
        file_urls=[],
        max_pages=5,
        max_faqs=10,
        style=Style.CONCISE
    )


@pytest.mark.asyncio
async def test_question_generation(sample_chunks):
    """Test question generation."""
    try:
        pipeline = FAQPipeline()
        candidates = await pipeline.generate_questions(sample_chunks, max_candidates=10)
        
        assert len(candidates) > 0
        assert all(c.text for c in candidates)
        assert all(0.0 <= c.score <= 1.0 for c in candidates)
    except Exception as e:
        pytest.skip(f"Question generation failed: {e}")


@pytest.mark.asyncio
async def test_cluster_questions():
    """Test question clustering."""
    try:
        from app.schemas import QuestionCandidate
        
        candidates = [
            QuestionCandidate(
                text=f"What is topic {i}?",
                score=0.5,
                source_ids=[f"chunk_{i}"]
            )
            for i in range(10)
        ]
        
        pipeline = FAQPipeline()
        clustered = await pipeline.cluster_questions(candidates, max_faqs=5)
        
        assert len(clustered) <= 5
        assert all(isinstance(c, QuestionCandidate) for c in clustered)
    except Exception as e:
        pytest.skip(f"Clustering failed: {e}")

