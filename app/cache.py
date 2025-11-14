"""Caching layer for embeddings and API responses."""

import hashlib
import json
import logging
import pickle
from pathlib import Path
from typing import Optional, Any
from datetime import datetime, timedelta

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmbeddingCache:
    """Cache for text embeddings."""
    
    def __init__(self, cache_dir: str = None, ttl_seconds: int = None):
        """Initialize embedding cache."""
        self.cache_dir = Path(cache_dir or settings.cache_dir) / "embeddings"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(seconds=ttl_seconds or settings.embedding_cache_ttl)
        self.enabled = settings.cache_enabled
    
    def _get_cache_key(self, text: str) -> str:
        """Generate cache key from text."""
        # Normalize text and create hash
        normalized = text.strip().lower()
        return hashlib.sha256(normalized.encode()).hexdigest()
    
    def _get_cache_path(self, key: str) -> Path:
        """Get cache file path."""
        return self.cache_dir / f"{key}.pkl"
    
    def get(self, text: str) -> Optional[list]:
        """Get cached embedding."""
        if not self.enabled:
            return None
        
        try:
            key = self._get_cache_key(text)
            cache_path = self._get_cache_path(key)
            
            if not cache_path.exists():
                return None
            
            # Check TTL
            mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
            if datetime.now() - mtime > self.ttl:
                cache_path.unlink()  # Expired
                return None
            
            # Load cached embedding
            with open(cache_path, "rb") as f:
                data = pickle.load(f)
                return data.get("embedding")
        
        except Exception as e:
            logger.warning(f"Error reading cache: {e}")
            return None
    
    def set(self, text: str, embedding: list):
        """Cache embedding."""
        if not self.enabled:
            return
        
        try:
            key = self._get_cache_key(text)
            cache_path = self._get_cache_path(key)
            
            data = {
                "embedding": embedding,
                "cached_at": datetime.now().isoformat()
            }
            
            with open(cache_path, "wb") as f:
                pickle.dump(data, f)
        
        except Exception as e:
            logger.warning(f"Error writing cache: {e}")
    
    def clear(self):
        """Clear all cached embeddings."""
        try:
            for cache_file in self.cache_dir.glob("*.pkl"):
                cache_file.unlink()
            logger.info("Cleared embedding cache")
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")


class ResponseCache:
    """Cache for LLM API responses."""
    
    def __init__(self, cache_dir: str = None, ttl_seconds: int = 86400):
        """Initialize response cache."""
        self.cache_dir = Path(cache_dir or settings.cache_dir) / "responses"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(seconds=ttl_seconds)
        self.enabled = settings.cache_enabled
    
    def _get_cache_key(self, prompt: str, model: str = None) -> str:
        """Generate cache key from prompt."""
        key_data = f"{prompt}_{model or 'default'}"
        return hashlib.sha256(key_data.encode()).hexdigest()
    
    def _get_cache_path(self, key: str) -> Path:
        """Get cache file path."""
        return self.cache_dir / f"{key}.json"
    
    def get(self, prompt: str, model: str = None) -> Optional[str]:
        """Get cached response."""
        if not self.enabled:
            return None
        
        try:
            key = self._get_cache_key(prompt, model)
            cache_path = self._get_cache_path(key)
            
            if not cache_path.exists():
                return None
            
            # Check TTL
            mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
            if datetime.now() - mtime > self.ttl:
                cache_path.unlink()
                return None
            
            # Load cached response
            with open(cache_path, "r") as f:
                data = json.load(f)
                return data.get("response")
        
        except Exception as e:
            logger.warning(f"Error reading response cache: {e}")
            return None
    
    def set(self, prompt: str, response: str, model: str = None):
        """Cache response."""
        if not self.enabled:
            return
        
        try:
            key = self._get_cache_key(prompt, model)
            cache_path = self._get_cache_path(key)
            
            data = {
                "response": response,
                "model": model,
                "cached_at": datetime.now().isoformat()
            }
            
            with open(cache_path, "w") as f:
                json.dump(data, f)
        
        except Exception as e:
            logger.warning(f"Error writing response cache: {e}")


# Global cache instances
embedding_cache = EmbeddingCache()
response_cache = ResponseCache()

