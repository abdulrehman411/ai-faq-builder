"""Utility functions for retry logic, rate limiting, and helpers."""

import asyncio
import logging
import time
from functools import wraps
from typing import Any, Callable, Optional, TypeVar
from urllib.parse import urlparse, urljoin
import aiohttp
from aiohttp import ClientTimeout

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T")
# Lazy load settings to avoid validation errors on import
_settings = None

def get_settings_lazy():
    """Lazy load settings to avoid import-time validation errors."""
    global _settings
    if _settings is None:
        _settings = get_settings()
    return _settings

settings = None  # Will be set lazily when needed


def retry_with_backoff(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,)
):
    """Decorator for retry logic with exponential backoff."""
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            delay = initial_delay
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        await asyncio.sleep(delay)
                        delay *= backoff_factor
                    else:
                        logger.error(f"All {max_retries} attempts failed")
            raise last_exception
        
        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            delay = initial_delay
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries - 1:
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries} failed: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        logger.error(f"All {max_retries} attempts failed")
            raise last_exception
        
        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


class RateLimiter:
    """Simple rate limiter for API calls."""
    
    def __init__(self, max_requests: int, window_seconds: int):
        """Initialize rate limiter."""
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = []
        self.lock = asyncio.Lock()
    
    async def acquire(self):
        """Acquire permission to make a request."""
        async with self.lock:
            now = time.time()
            # Remove old requests outside the window
            self.requests = [req_time for req_time in self.requests 
                           if now - req_time < self.window_seconds]
            
            if len(self.requests) >= self.max_requests:
                # Wait until the oldest request expires
                sleep_time = self.window_seconds - (now - self.requests[0]) + 0.1
                if sleep_time > 0:
                    logger.debug(f"Rate limit reached, waiting {sleep_time:.2f}s")
                    await asyncio.sleep(sleep_time)
                    # Clean up again after waiting
                    now = time.time()
                    self.requests = [req_time for req_time in self.requests 
                                   if now - req_time < self.window_seconds]
            
            self.requests.append(time.time())


# Global rate limiter for OpenAI API (lazy initialization)
_openai_rate_limiter = None

def get_openai_rate_limiter():
    """Get or create OpenAI rate limiter."""
    global _openai_rate_limiter
    if _openai_rate_limiter is None:
        s = get_settings_lazy()
        _openai_rate_limiter = RateLimiter(
            max_requests=s.rate_limit_requests,
            window_seconds=s.rate_limit_window
        )
    return _openai_rate_limiter

# Create a class that acts like RateLimiter but lazy-loads
class LazyRateLimiter:
    """Lazy-loading wrapper for rate limiter."""
    def acquire(self):
        return get_openai_rate_limiter().acquire()

openai_rate_limiter = LazyRateLimiter()


def validate_url(url: str) -> bool:
    """Validate URL format."""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def normalize_url(url: str, base_url: Optional[str] = None) -> str:
    """Normalize and resolve URL."""
    if base_url:
        url = urljoin(base_url, url)
    parsed = urlparse(url)
    # Remove fragment and normalize
    normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    if parsed.query:
        normalized += f"?{parsed.query}"
    return normalized


def get_domain(url: str) -> str:
    """Extract domain from URL."""
    try:
        parsed = urlparse(url)
        return parsed.netloc
    except Exception:
        return ""


def is_same_domain(url1: str, url2: str) -> bool:
    """Check if two URLs are from the same domain."""
    return get_domain(url1) == get_domain(url2)


def clean_text(text: str) -> str:
    """Clean and normalize text."""
    # Remove excessive whitespace
    import re
    text = re.sub(r'\s+', ' ', text)
    # Remove leading/trailing whitespace
    text = text.strip()
    return text


def truncate_text(text: str, max_length: int = 1000, suffix: str = "...") -> str:
    """Truncate text to max length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def setup_logging(level: str = "INFO"):
    """Setup structured logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


async def fetch_url(
    url: str,
    timeout: int = 30,
    headers: Optional[dict] = None
) -> tuple[str, bytes]:
    """Fetch URL content with retry logic."""
    default_headers = {
        "User-Agent": "Mozilla/5.0 (compatible; AI-FAQ-Builder/1.0)"
    }
    if headers:
        default_headers.update(headers)
    
    timeout_config = ClientTimeout(total=timeout)
    
    @retry_with_backoff(max_retries=3, exceptions=(aiohttp.ClientError, asyncio.TimeoutError))
    async def _fetch():
        async with aiohttp.ClientSession(timeout=timeout_config) as session:
            async with session.get(url, headers=default_headers) as response:
                response.raise_for_status()
                content = await response.read()
                content_type = response.headers.get("Content-Type", "")
                return content_type, content
    
    return await _fetch()

