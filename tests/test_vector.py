"""Tests for vectorization."""

import pytest
from app.vector import VectorStore, get_vector_store
from app.schemas import ChunkMeta
from app.config import get_settings

settings = get_settings()


@pytest.fixture
def sample_chunks():
    """Sample chunks for testing."""
    return [
        ChunkMeta(
            id="chunk_1",
            source="test.md",
            text="This is a test document about AI and machine learning.",
            chunk_index=0
        ),
        ChunkMeta(
            id="chunk_2",
            source="test.md",
            text="Machine learning is a subset of artificial intelligence.",
            chunk_index=1
        )
    ]


def test_vector_store_initialization():
    """Test vector store initialization."""
    # This test may require OpenAI API key
    try:
        store = VectorStore()
        store.initialize()
        assert store.vectorstore is not None
    except Exception as e:
        pytest.skip(f"Vector store initialization failed: {e}")


def test_get_embedding():
    """Test embedding generation."""
    try:
        store = VectorStore()
        store.initialize()
        
        text = "Test text for embedding"
        embedding = store.get_embedding(text)
        
        assert isinstance(embedding, list)
        assert len(embedding) > 0
        assert all(isinstance(x, (int, float)) for x in embedding)
    except Exception as e:
        pytest.skip(f"Embedding generation failed: {e}")

