"""FastAPI endpoints for FAQ builder."""

import logging
import tempfile
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.schemas import IngestSpec, BuildRequest, BuildResponse, FAQPackage, Style
from app.config import get_settings
from app.ingest import ingest_from_spec
from app.chunk import process_chunks
from app.pipeline import FAQPipeline
from app.export import export_markdown, export_html, export_json, export_csv
from app.utils import setup_logging

logger = logging.getLogger(__name__)
settings = get_settings()
setup_logging(settings.log_level)

app = FastAPI(
    title="AI FAQ Builder API",
    description="Automated FAQ generation from documents and websites",
    version="0.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global pipeline instance
pipeline: Optional[FAQPipeline] = None


def get_pipeline() -> FAQPipeline:
    """Get or create pipeline instance."""
    global pipeline
    if pipeline is None:
        pipeline = FAQPipeline()
    return pipeline


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": "0.1.0"}


@app.post("/build_faq", response_model=BuildResponse)
async def build_faq(request: BuildRequest):
    """
    Main endpoint to build FAQs from domain or files.
    
    Args:
        request: BuildRequest with IngestSpec
        
    Returns:
        BuildResponse with FAQPackage or error
    """
    try:
        spec = request.spec
        
        if not spec.has_input:
            raise HTTPException(
                status_code=400,
                detail="Either domain_url or file_urls must be provided"
            )
        
        logger.info(f"Building FAQ: domain={spec.domain_url}, files={len(spec.file_urls)}")
        
        # Step 1: Ingest content
        chunks = await ingest_from_spec(
            domain_url=spec.domain_url,
            file_urls=spec.file_urls,
            max_pages=spec.max_pages
        )
        
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="No content could be extracted from the provided sources"
            )
        
        # Step 2: Process chunks
        processed_chunks = process_chunks(chunks, enrich=True)
        
        if not processed_chunks:
            raise HTTPException(
                status_code=400,
                detail="No valid chunks could be created from the content"
            )
        
        # Step 3: Run pipeline
        faq_pipeline = get_pipeline()
        package = await faq_pipeline.run_pipeline(spec, processed_chunks)
        
        if not package.faqs:
            raise HTTPException(
                status_code=500,
                detail="FAQ generation completed but no FAQs were created"
            )
        
        return BuildResponse(
            success=True,
            package=package,
            error=None
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error building FAQ: {e}", exc_info=True)
        
        # Provide user-friendly error messages for common issues
        error_message = str(e)
        if "quota" in error_message.lower() or "429" in error_message:
            error_message = (
                "Google Gemini API quota exceeded. "
                "The free tier has very limited quota. "
                "Options:\n"
                "1. Wait for quota to reset (usually daily)\n"
                "2. Upgrade to a paid Google Cloud plan\n"
                "3. Use a different API key with available quota\n"
                "See: https://ai.google.dev/gemini-api/docs/rate-limits"
            )
        elif "api key" in error_message.lower() or "authentication" in error_message.lower():
            error_message = (
                "Google API authentication failed. "
                "Please check your GOOGLE_API_KEY in .env file."
            )
        
        return BuildResponse(
            success=False,
            package=None,
            error=error_message
        )


@app.post("/build_faq_upload")
async def build_faq_upload(
    domain_url: Optional[str] = Form(None),
    max_pages: int = Form(5),
    max_faqs: int = Form(20),
    style: str = Form("concise"),
    files: list[UploadFile] = File(None)
):
    """
    Build FAQ with file uploads.
    
    Args:
        domain_url: Optional domain URL
        max_pages: Max pages to crawl
        max_faqs: Max FAQs to generate
        style: Answer style
        files: Uploaded files
        
    Returns:
        BuildResponse
    """
    try:
        # Save uploaded files temporarily
        file_paths = []
        if files:
            temp_dir = Path(tempfile.mkdtemp())
            for file in files:
                file_path = temp_dir / file.filename
                content = await file.read()
                file_path.write_bytes(content)
                file_paths.append(str(file_path))
        
        # Create spec
        try:
            style_enum = Style(style)
        except ValueError:
            style_enum = Style.CONCISE
        
        spec = IngestSpec(
            domain_url=domain_url if domain_url and domain_url.strip() else None,
            file_urls=file_paths,
            max_pages=max_pages,
            max_faqs=max_faqs,
            style=style_enum
        )
        
        request = BuildRequest(spec=spec)
        return await build_faq(request)
    
    except Exception as e:
        logger.error(f"Error in upload endpoint: {e}", exc_info=True)
        
        # Provide user-friendly error messages
        error_message = str(e)
        if "quota" in error_message.lower() or "429" in error_message:
            error_message = (
                "Google Gemini API quota exceeded. "
                "The free tier has very limited quota. "
                "Please wait for quota reset or upgrade to a paid plan. "
                "See: https://ai.google.dev/gemini-api/docs/rate-limits"
            )
        elif "api key" in error_message.lower() or "authentication" in error_message.lower():
            error_message = (
                "Google API authentication failed. "
                "Please check your GOOGLE_API_KEY in .env file."
            )
        
        raise HTTPException(status_code=500, detail=error_message)


@app.post("/download/{file_type}")
async def download_file(
    file_type: str,
    package: FAQPackage
):
    """
    Download FAQ in specified format.
    
    Args:
        file_type: Format (md, html, json, csv)
        package: FAQPackage object
        
    Returns:
        File download
    """
    try:
        
        # Create temp file
        temp_dir = Path(tempfile.mkdtemp())
        
        if file_type == "md":
            content = export_markdown(package)
            file_path = temp_dir / "faq.md"
            file_path.write_text(content, encoding="utf-8")
            return FileResponse(
                str(file_path),
                media_type="text/markdown",
                filename="faq.md"
            )
        
        elif file_type == "html":
            content = export_html(package)
            file_path = temp_dir / "faq.html"
            file_path.write_text(content, encoding="utf-8")
            return FileResponse(
                str(file_path),
                media_type="text/html",
                filename="faq.html"
            )
        
        elif file_type == "json":
            content = export_json(package)
            file_path = temp_dir / "faq.json"
            file_path.write_text(content, encoding="utf-8")
            return FileResponse(
                str(file_path),
                media_type="application/json",
                filename="faq.json"
            )
        
        elif file_type == "csv":
            content = export_csv(package)
            file_path = temp_dir / "faq.csv"
            file_path.write_text(content, encoding="utf-8")
            return FileResponse(
                str(file_path),
                media_type="text/csv",
                filename="faq.csv"
            )
        
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_type}")
    
    except Exception as e:
        logger.error(f"Error downloading file: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run(
        "app.api:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower()
    )

