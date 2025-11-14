"""Ingestion layer for domain crawling and file parsing."""

import asyncio
import logging
from pathlib import Path
from typing import List, Optional, Set
from urllib.parse import urljoin, urlparse
import aiohttp
import trafilatura
import fitz  # PyMuPDF
from langchain_community.document_loaders import TextLoader, UnstructuredMarkdownLoader

from app.schemas import ChunkMeta
from app.utils import (
    fetch_url, validate_url, normalize_url, get_domain, 
    is_same_domain, clean_text, retry_with_backoff
)

logger = logging.getLogger(__name__)


async def fetch_domain_pages(
    base_url: str,
    max_pages: int = 5,
    timeout: int = 30
) -> List[ChunkMeta]:
    """
    Crawl domain pages (depth-1) and extract text.
    
    Args:
        base_url: Starting URL
        max_pages: Maximum pages to crawl
        timeout: Request timeout in seconds
        
    Returns:
        List of ChunkMeta objects with extracted content
    """
    if not validate_url(base_url):
        raise ValueError(f"Invalid URL: {base_url}")
    
    base_domain = get_domain(base_url)
    visited: Set[str] = set()
    to_visit: List[str] = [base_url]
    results: List[ChunkMeta] = []
    
    logger.info(f"Starting crawl from {base_url} (max {max_pages} pages)")
    
    async def extract_page_content(url: str) -> Optional[ChunkMeta]:
        """Extract content from a single page."""
        try:
            content_type, content_bytes = await fetch_url(url, timeout=timeout)
            
            # Try trafilatura for HTML
            if "html" in content_type.lower() or url.endswith((".html", ".htm")):
                html_text = content_bytes.decode("utf-8", errors="ignore")
                extracted = trafilatura.extract(html_text)
                
                if extracted:
                    text = clean_text(extracted)
                    if len(text) > 100:  # Minimum content threshold
                        return ChunkMeta(
                            id=f"url_{len(results)}",
                            source=url,
                            text=text,
                            chunk_index=0,
                            metadata={"content_type": "html", "domain": base_domain}
                        )
            
            logger.warning(f"Could not extract content from {url}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            return None
    
    # Extract base page
    base_content = await extract_page_content(base_url)
    if base_content:
        results.append(base_content)
        visited.add(normalize_url(base_url))
    
    # Find links on base page
    try:
        content_type, content_bytes = await fetch_url(base_url, timeout=timeout)
        if "html" in content_type.lower():
            html_text = content_bytes.decode("utf-8", errors="ignore")
            
            # Simple link extraction
            import re
            link_pattern = r'href=["\']([^"\']+)["\']'
            links = re.findall(link_pattern, html_text, re.IGNORECASE)
            
            for link in links:
                if len(results) >= max_pages:
                    break
                
                # Resolve relative URLs
                full_url = normalize_url(link, base_url)
                normalized = normalize_url(full_url)
                
                # Check if same domain and not visited
                if (is_same_domain(full_url, base_url) and 
                    normalized not in visited and
                    not any(ext in full_url.lower() for ext in ['.pdf', '.zip', '.jpg', '.png', '.gif'])):
                    
                    to_visit.append(full_url)
                    visited.add(normalized)
                    
                    # Extract content
                    content = await extract_page_content(full_url)
                    if content:
                        results.append(content)
                        logger.info(f"Extracted page {len(results)}/{max_pages}: {full_url}")
                    
                    if len(results) >= max_pages:
                        break
    except Exception as e:
        logger.error(f"Error finding links: {e}")
    
    logger.info(f"Crawled {len(results)} pages from {base_url}")
    return results


async def load_pdf(file_path_or_url: str) -> List[ChunkMeta]:
    """
    Load PDF file and extract text.
    
    Args:
        file_path_or_url: Local file path or URL
        
    Returns:
        List of ChunkMeta objects
    """
    chunks: List[ChunkMeta] = []
    
    try:
        # Handle URL
        if file_path_or_url.startswith(("http://", "https://")):
            content_type, content_bytes = await fetch_url(file_path_or_url)
            # Save to temp file for PyMuPDF
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(content_bytes)
                pdf_path = tmp.name
        else:
            pdf_path = file_path_or_url
        
        # Extract with PyMuPDF
        doc = fitz.open(pdf_path)
        
        for page_num, page in enumerate(doc):
            text = page.get_text()
            if text.strip():
                chunks.append(ChunkMeta(
                    id=f"pdf_{len(chunks)}",
                    source=file_path_or_url,
                    text=clean_text(text),
                    chunk_index=len(chunks),
                    page_number=page_num + 1,
                    metadata={"file_type": "pdf", "total_pages": len(doc)}
                ))
        
        doc.close()
        
        # Clean up temp file if created
        if file_path_or_url.startswith(("http://", "https://")):
            Path(pdf_path).unlink()
        
        logger.info(f"Extracted {len(chunks)} pages from PDF: {file_path_or_url}")
        
    except Exception as e:
        logger.error(f"Error loading PDF {file_path_or_url}: {e}")
        raise
    
    return chunks


async def load_markdown(file_path_or_text: str, is_text: bool = False) -> List[ChunkMeta]:
    """
    Load Markdown file or text.
    
    Args:
        file_path_or_text: File path or markdown text
        is_text: If True, treat as text content rather than file path
        
    Returns:
        List of ChunkMeta objects
    """
    chunks: List[ChunkMeta] = []
    
    try:
        if is_text:
            # Direct text input
            text = clean_text(file_path_or_text)
            if text:
                chunks.append(ChunkMeta(
                    id="md_0",
                    source="uploaded_markdown",
                    text=text,
                    chunk_index=0,
                    metadata={"file_type": "markdown", "source": "text_input"}
                ))
        else:
            # File path
            if file_path_or_text.startswith(("http://", "https://")):
                # URL - fetch first
                content_type, content_bytes = await fetch_url(file_path_or_text)
                text = content_bytes.decode("utf-8", errors="ignore")
                source = file_path_or_text
            else:
                # Local file
                path = Path(file_path_or_text)
                if not path.exists():
                    raise FileNotFoundError(f"File not found: {file_path_or_text}")
                text = path.read_text(encoding="utf-8")
                source = str(path)
            
            # Use LangChain loader for better parsing
            try:
                loader = UnstructuredMarkdownLoader(file_path_or_text)
                docs = loader.load()
                for i, doc in enumerate(docs):
                    chunks.append(ChunkMeta(
                        id=f"md_{i}",
                        source=source,
                        text=clean_text(doc.page_content),
                        chunk_index=i,
                        metadata={"file_type": "markdown", **doc.metadata}
                    ))
            except Exception:
                # Fallback to simple text extraction
                text = clean_text(text)
                if text:
                    chunks.append(ChunkMeta(
                        id="md_0",
                        source=source,
                        text=text,
                        chunk_index=0,
                        metadata={"file_type": "markdown"}
                    ))
        
        logger.info(f"Extracted {len(chunks)} chunks from Markdown: {file_path_or_text}")
        
    except Exception as e:
        logger.error(f"Error loading Markdown {file_path_or_text}: {e}")
        raise
    
    return chunks


async def ingest_from_spec(
    domain_url: Optional[str] = None,
    file_urls: List[str] = None,
    max_pages: int = 5
) -> List[ChunkMeta]:
    """
    Ingest content based on specification.
    
    Args:
        domain_url: Domain to crawl
        file_urls: List of file URLs/paths
        max_pages: Max pages for domain crawl
        
    Returns:
        Combined list of ChunkMeta objects
    """
    all_chunks: List[ChunkMeta] = []
    
    # Crawl domain if provided
    if domain_url:
        try:
            domain_chunks = await fetch_domain_pages(domain_url, max_pages=max_pages)
            all_chunks.extend(domain_chunks)
        except Exception as e:
            logger.error(f"Error crawling domain {domain_url}: {e}")
            raise
    
    # Load files
    if file_urls:
        tasks = []
        for file_url in file_urls:
            file_lower = file_url.lower()
            if file_lower.endswith(".pdf"):
                tasks.append(load_pdf(file_url))
            elif file_lower.endswith((".md", ".markdown")):
                tasks.append(load_markdown(file_url))
            elif file_lower.endswith((".html", ".htm")):
                # Treat as HTML, extract with trafilatura
                async def load_html(url: str):
                    try:
                        content_type, content_bytes = await fetch_url(url)
                        html_text = content_bytes.decode("utf-8", errors="ignore")
                        extracted = trafilatura.extract(html_text)
                        if extracted:
                            return [ChunkMeta(
                                id=f"html_{len(all_chunks)}",
                                source=url,
                                text=clean_text(extracted),
                                chunk_index=0,
                                metadata={"content_type": "html"}
                            )]
                    except Exception as e:
                        logger.error(f"Error loading HTML {url}: {e}")
                    return []
                tasks.append(load_html(file_url))
            else:
                logger.warning(f"Unsupported file type: {file_url}")
        
        # Process files in parallel
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, Exception):
                    logger.error(f"Error processing file: {result}")
                elif isinstance(result, list):
                    all_chunks.extend(result)
                else:
                    all_chunks.extend(result)
    
    logger.info(f"Total ingested chunks: {len(all_chunks)}")
    return all_chunks

