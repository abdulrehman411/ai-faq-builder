"""Smart chunking strategies for text documents."""

import logging
import re
from typing import List
try:
    from langchain.text_splitter import RecursiveCharacterTextSplitter
except ImportError:
    # Fallback for newer LangChain versions
    from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.schemas import ChunkMeta
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def chunk_documents(chunks: List[ChunkMeta]) -> List[ChunkMeta]:
    """
    Split documents into smaller chunks with overlap.
    
    Args:
        chunks: List of ChunkMeta objects (may be large documents)
        
    Returns:
        List of smaller ChunkMeta chunks
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    all_chunks: List[ChunkMeta] = []
    
    for original_chunk in chunks:
        # Split the text
        split_texts = splitter.split_text(original_chunk.text)
        
        # Create new chunks with metadata
        for i, text in enumerate(split_texts):
            # Skip very short chunks
            if len(text.strip()) < 50:
                continue
            
            new_chunk = ChunkMeta(
                id=f"{original_chunk.id}_chunk_{i}",
                source=original_chunk.source,
                text=text.strip(),
                chunk_index=i,
                page_number=original_chunk.page_number,
                metadata={
                    **original_chunk.metadata,
                    "original_chunk_id": original_chunk.id,
                    "total_chunks": len(split_texts)
                }
            )
            all_chunks.append(new_chunk)
    
    logger.info(f"Split {len(chunks)} documents into {len(all_chunks)} chunks")
    return all_chunks


def score_chunk_quality(chunk: ChunkMeta) -> float:
    """
    Score chunk quality (0-1).
    
    Factors:
    - Length (optimal range)
    - Completeness (ends with sentence)
    - Structure (has paragraphs/lists)
    """
    score = 0.0
    text = chunk.text
    
    # Length score (optimal around chunk_size)
    length = len(text)
    if settings.chunk_size * 0.7 <= length <= settings.chunk_size * 1.3:
        score += 0.4
    elif settings.chunk_size * 0.5 <= length <= settings.chunk_size * 1.5:
        score += 0.2
    
    # Completeness (ends with sentence)
    if re.search(r'[.!?]\s*$', text):
        score += 0.3
    
    # Structure (has multiple sentences/paragraphs)
    sentences = re.split(r'[.!?]+\s+', text)
    if len(sentences) >= 3:
        score += 0.2
    elif len(sentences) >= 2:
        score += 0.1
    
    # Has meaningful content (not just whitespace/punctuation)
    if re.search(r'[a-zA-Z]{3,}', text):
        score += 0.1
    
    return min(score, 1.0)


def enrich_chunk_metadata(chunk: ChunkMeta) -> ChunkMeta:
    """Enrich chunk with additional metadata."""
    text = chunk.text
    
    # Detect section headers
    headers = re.findall(r'^#+\s+(.+)$', text, re.MULTILINE)
    if headers:
        chunk.metadata["headers"] = headers
    
    # Detect lists
    has_list = bool(re.search(r'^[\*\-\+]\s+', text, re.MULTILINE))
    chunk.metadata["has_list"] = has_list
    
    # Word count
    words = len(text.split())
    chunk.metadata["word_count"] = words
    
    # Quality score
    chunk.metadata["quality_score"] = score_chunk_quality(chunk)
    
    return chunk


def process_chunks(chunks: List[ChunkMeta], enrich: bool = True) -> List[ChunkMeta]:
    """
    Process chunks: split large ones and optionally enrich metadata.
    
    Args:
        chunks: List of ChunkMeta objects
        enrich: Whether to enrich metadata
        
    Returns:
        Processed chunks
    """
    # Split large chunks
    processed = chunk_documents(chunks)
    
    # Enrich metadata if requested
    if enrich:
        processed = [enrich_chunk_metadata(chunk) for chunk in processed]
    
    # Filter low-quality chunks
    quality_threshold = 0.3
    filtered = [
        chunk for chunk in processed
        if chunk.metadata.get("quality_score", 0.5) >= quality_threshold
    ]
    
    logger.info(f"Processed {len(chunks)} chunks into {len(filtered)} quality chunks")
    return filtered

