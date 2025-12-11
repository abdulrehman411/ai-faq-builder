"""Vectorization with ChromaDB and embedding caching."""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_community.vectorstores import Chroma
try:
    from langchain.schema import Document
except ImportError:
    # Fallback for newer LangChain versions
    from langchain_core.documents import Document

from app.schemas import ChunkMeta
from app.config import get_settings
from app.cache import embedding_cache
from app.utils import retry_with_backoff

logger = logging.getLogger(__name__)
settings = get_settings()


class VectorStore:
    """ChromaDB vector store with caching."""
    
    def __init__(self):
        """Initialize vector store."""
        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,
            google_api_key=settings.google_api_key
        )
        self.vectorstore: Chroma = None
        self.collection_name = settings.chroma_collection_name
        self.persist_directory = settings.chroma_persist_dir
    
    def initialize(self):
        """Initialize or load ChromaDB collection."""
        try:
            self.vectorstore = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
                persist_directory=self.persist_directory
            )
            logger.info(f"Initialized ChromaDB at {self.persist_directory}")
        except Exception as e:
            logger.error(f"Error initializing ChromaDB: {e}")
            raise
    
    async def upsert_chunks(self, chunks: List[ChunkMeta]):
        """
        Add chunks to vector store with caching.
        
        Args:
            chunks: List of ChunkMeta objects
        """
        if not self.vectorstore:
            self.initialize()
        
        # Prepare documents
        texts = [chunk.text for chunk in chunks]
        metadatas = [
            {
                "source": chunk.source,
                "chunk_id": chunk.id,
                "chunk_index": chunk.chunk_index,
                **chunk.metadata
            }
            for chunk in chunks
        ]
        
        # Create LangChain documents
        documents = [
            Document(page_content=text, metadata=meta)
            for text, meta in zip(texts, metadatas)
        ]
        
        # Add to vector store
        try:
            self.vectorstore.add_documents(documents)
            self.vectorstore.persist()
            logger.info(f"Upserted {len(chunks)} chunks to vector store")
        except Exception as e:
            error_str = str(e).lower()
            if "quota" in error_str or "rate limit" in error_str or "429" in str(e):
                logger.error(f"Google Gemini API quota exceeded during vector store upsert: {e}")
                from langchain_google_genai._common import GoogleGenerativeAIError
                raise GoogleGenerativeAIError(
                    f"Google Gemini API quota exceeded. "
                    f"Free tier has very limited quota. "
                    f"Please wait for quota reset or upgrade to a paid plan. "
                    f"See: https://ai.google.dev/gemini-api/docs/rate-limits"
                ) from e
            logger.error(f"Error upserting chunks: {e}")
            raise
    
    def retrieve(
        self,
        query: str,
        k: int = None,
        filter_dict: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve similar chunks for a query.
        
        Args:
            query: Search query
            k: Number of results (default from settings)
            filter_dict: Metadata filters
            
        Returns:
            List of dicts with text, source, chunk_id, score
        """
        if not self.vectorstore:
            self.initialize()
        
        k = k or settings.retrieval_k
        
        try:
            # Similarity search
            if filter_dict:
                results = self.vectorstore.similarity_search_with_score(
                    query, k=k, filter=filter_dict
                )
            else:
                results = self.vectorstore.similarity_search_with_score(query, k=k)
            
            # Format results
            formatted = []
            for doc, score in results:
                formatted.append({
                    "text": doc.page_content,
                    "source": doc.metadata.get("source"),
                    "chunk_id": doc.metadata.get("chunk_id"),
                    "score": float(score),
                    "metadata": doc.metadata
                })
            
            logger.debug(f"Retrieved {len(formatted)} results for query: {query[:50]}...")
            return formatted
        
        except Exception as e:
            logger.error(f"Error retrieving: {e}")
            return []
    
    def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding for text with caching.
        
        Args:
            text: Text to embed
            
        Returns:
            Embedding vector
        """
        # Check cache first
        cached = embedding_cache.get(text)
        if cached is not None:
            return cached
        
        # Generate embedding with retry logic
        @retry_with_backoff(
            max_retries=3,
            initial_delay=1.0,
            exceptions=(Exception,)
        )
        def _embed_with_retry(t: str) -> List[float]:
            try:
                return self.embeddings.embed_query(t)
            except Exception as e:
                # Handle Google API specific errors
                error_str = str(e).lower()
                if "quota" in error_str or "rate limit" in error_str:
                    logger.warning(f"Rate limit/quota error: {e}")
                    raise
                elif "invalid" in error_str or "authentication" in error_str:
                    logger.error(f"Authentication/Invalid error: {e}")
                    raise
                else:
                    logger.warning(f"Embedding error (will retry): {e}")
                    raise
        
        embedding = _embed_with_retry(text)
        
        # Cache it
        embedding_cache.set(text, embedding)
        
        return embedding
    
    def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Get embeddings for multiple texts in batch (optimized for Google API).
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        # Check cache for all texts first
        cached_results = {}
        texts_to_embed = []
        indices_to_embed = []
        
        for i, text in enumerate(texts):
            cached = embedding_cache.get(text)
            if cached is not None:
                cached_results[i] = cached
            else:
                texts_to_embed.append(text)
                indices_to_embed.append(i)
        
        # If all cached, return in order
        if not texts_to_embed:
            return [cached_results[i] for i in range(len(texts))]
        
        # Batch embed remaining texts
        @retry_with_backoff(
            max_retries=3,
            initial_delay=1.0,
            exceptions=(Exception,)
        )
        def _batch_embed_with_retry(texts_list: List[str]) -> List[List[float]]:
            try:
                # Use embed_documents for batch processing (more efficient)
                return self.embeddings.embed_documents(texts_list)
            except Exception as e:
                # Handle Google API specific errors
                error_str = str(e).lower()
                if "quota" in error_str or "rate limit" in error_str or "429" in str(e):
                    # Quota exceeded - don't retry, raise immediately with helpful message
                    logger.error(f"Google Gemini API quota exceeded: {e}")
                    from langchain_google_genai._common import GoogleGenerativeAIError
                    raise GoogleGenerativeAIError(
                        f"Google Gemini API quota exceeded. "
                        f"Free tier has very limited quota. "
                        f"Please wait for quota reset or upgrade to a paid plan. "
                        f"See: https://ai.google.dev/gemini-api/docs/rate-limits"
                    ) from e
                elif "invalid" in error_str or "authentication" in error_str:
                    logger.error(f"Authentication/Invalid error: {e}")
                    raise
                else:
                    logger.warning(f"Batch embedding error (will retry): {e}")
                    raise
        
        try:
            batch_embeddings = _batch_embed_with_retry(texts_to_embed)
            
            # Cache the new embeddings
            for text, embedding in zip(texts_to_embed, batch_embeddings):
                embedding_cache.set(text, embedding)
            
            # Combine cached and new embeddings in correct order
            all_embeddings = [None] * len(texts)
            for i, emb in cached_results.items():
                all_embeddings[i] = emb
            for idx, emb in zip(indices_to_embed, batch_embeddings):
                all_embeddings[idx] = emb
            
            return all_embeddings
        except Exception as e:
            logger.error(f"Error in batch embedding: {e}")
            # Fallback to individual embeddings
            logger.info("Falling back to individual embedding calls")
            return [self.get_embedding(text) for text in texts]
    
    async def get_embeddings_batch_async(self, texts: List[str]) -> List[List[float]]:
        """
        Async version of batch embeddings (non-blocking).
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        # Run batch embedding in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.get_embeddings_batch, texts)
    
    def clear(self):
        """Clear the vector store."""
        try:
            if self.vectorstore:
                # Delete collection
                import chromadb
                client = chromadb.PersistentClient(path=self.persist_directory)
                try:
                    client.delete_collection(self.collection_name)
                except Exception:
                    pass
                self.vectorstore = None
            logger.info("Cleared vector store")
        except Exception as e:
            logger.error(f"Error clearing vector store: {e}")


# Global vector store instance
_vector_store: VectorStore = None


def get_vector_store() -> VectorStore:
    """Get or create vector store instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
        _vector_store.initialize()
    return _vector_store

