"""Tests for chunking strategies."""

import pytest
from app.chunk import chunk_documents, score_chunk_quality, process_chunks
from app.schemas import ChunkMeta


def test_chunk_documents():
    """Test document chunking."""
    chunks = [
        ChunkMeta(
            id="doc_1",
            source="test.md",
            text="This is a long document. " * 100,  # Long text
            chunk_index=0
        )
    ]
    
    result = chunk_documents(chunks)
    
    assert len(result) > len(chunks)  # Should be split
    assert all(isinstance(c, ChunkMeta) for c in result)


def test_score_chunk_quality():
    """Test chunk quality scoring."""
    good_chunk = ChunkMeta(
        id="good",
        source="test.md",
        text="This is a complete sentence. It has multiple sentences. Good quality chunk.",
        chunk_index=0
    )
    
    bad_chunk = ChunkMeta(
        id="bad",
        source="test.md",
        text="Short.",
        chunk_index=0
    )
    
    good_score = score_chunk_quality(good_chunk)
    bad_score = score_chunk_quality(bad_chunk)
    
    assert good_score > bad_score
    assert 0.0 <= good_score <= 1.0
    assert 0.0 <= bad_score <= 1.0


def test_process_chunks():
    """Test chunk processing pipeline."""
    chunks = [
        ChunkMeta(
            id="doc_1",
            source="test.md",
            text="Content here. " * 50,
            chunk_index=0
        )
    ]
    
    processed = process_chunks(chunks, enrich=True)
    
    assert len(processed) > 0
    assert all("quality_score" in c.metadata for c in processed)

