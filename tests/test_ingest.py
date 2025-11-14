"""Tests for ingestion layer."""

import pytest
from app.ingest import fetch_domain_pages, load_pdf, load_markdown
from app.schemas import ChunkMeta


@pytest.mark.asyncio
async def test_load_markdown_text():
    """Test loading markdown from text."""
    markdown_text = """
    # Test Document
    
    This is a test document with some content.
    
    ## Section 1
    
    More content here.
    """
    
    chunks = await load_markdown(markdown_text, is_text=True)
    
    assert len(chunks) > 0
    assert isinstance(chunks[0], ChunkMeta)
    assert "test document" in chunks[0].text.lower()


@pytest.mark.asyncio
async def test_load_markdown_file(tmp_path):
    """Test loading markdown from file."""
    md_file = tmp_path / "test.md"
    md_file.write_text("# Test\n\nContent here.")
    
    chunks = await load_markdown(str(md_file))
    
    assert len(chunks) > 0
    assert "test" in chunks[0].text.lower()


def test_chunk_metadata():
    """Test chunk metadata structure."""
    chunk = ChunkMeta(
        id="test_1",
        source="test.md",
        text="Test content",
        chunk_index=0
    )
    
    assert chunk.id == "test_1"
    assert chunk.source == "test.md"
    assert chunk.text == "Test content"
    assert chunk.chunk_index == 0

