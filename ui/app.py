"""Streamlit UI for AI FAQ Builder."""

import json
import logging
import sys
from pathlib import Path
from typing import Optional

# Add parent directory to path to allow imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from app.schemas import IngestSpec, Style, FAQPackage

# Configure page
st.set_page_config(
    page_title="AI FAQ Builder",
    page_icon="❓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# API endpoint (default to local)
API_URL = st.sidebar.text_input(
    "API URL",
    value="http://localhost:8000",
    help="FastAPI server URL"
)

# Session state
if "package" not in st.session_state:
    st.session_state.package = None
if "build_progress" not in st.session_state:
    st.session_state.build_progress = []


def create_session():
    """Create requests session with retry logic."""
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.3,
        status_forcelist=[500, 502, 503, 504]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def build_faq(spec: IngestSpec, files: list = None) -> Optional[FAQPackage]:
    """Call API to build FAQ."""
    session = create_session()
    
    try:
        if files:
            # Use upload endpoint
            files_data = []
            for file in files:
                files_data.append(("files", (file.name, file.read(), file.type)))
            
            data = {
                "domain_url": spec.domain_url or "",
                "max_pages": spec.max_pages,
                "max_faqs": spec.max_faqs,
                "style": spec.style.value
            }
            
            response = session.post(
                f"{API_URL}/build_faq_upload",
                data=data,
                files=files_data,
                timeout=120
            )
        else:
            # Use regular endpoint
            response = session.post(
                f"{API_URL}/build_faq",
                json={"spec": spec.model_dump()},
                timeout=120
            )
        
        response.raise_for_status()
        result = response.json()
        
        if result.get("success"):
            package_data = result.get("package")
            return FAQPackage(**package_data)
        else:
            st.error(f"Error: {result.get('error', 'Unknown error')}")
            return None
    
    except requests.exceptions.RequestException as e:
        st.error(f"API request failed: {e}")
        return None
    except Exception as e:
        st.error(f"Error: {e}")
        return None


# UI
st.title("❓ AI FAQ Builder")
st.markdown("Generate FAQs from websites or documents using AI")

# Sidebar configuration
st.sidebar.header("Configuration")

input_method = st.sidebar.radio(
    "Input Method",
    ["Domain URL", "File Upload", "Both"],
    help="Choose how to provide content"
)

style = st.sidebar.selectbox(
    "Answer Style",
    [s.value for s in Style],
    index=0,
    help="Tone of the generated answers"
)

max_pages = st.sidebar.slider(
    "Max Pages (for domain crawl)",
    min_value=1,
    max_value=10,
    value=5,
    help="Maximum pages to crawl from domain"
)

max_faqs = st.sidebar.slider(
    "Max FAQs",
    min_value=5,
    max_value=50,
    value=20,
    help="Maximum number of FAQs to generate"
)

# Main input area
st.header("Input")

domain_url = None
uploaded_files = None

if input_method in ["Domain URL", "Both"]:
    domain_url = st.text_input(
        "Domain URL",
        placeholder="https://example.com/docs",
        help="Enter a website URL to crawl"
    )

if input_method in ["File Upload", "Both"]:
    uploaded_files = st.file_uploader(
        "Upload Files",
        type=["pdf", "md", "markdown", "html", "htm"],
        accept_multiple_files=True,
        help="Upload PDF, Markdown, or HTML files (max 5)"
    )
    if uploaded_files and len(uploaded_files) > 5:
        st.warning("Maximum 5 files allowed. Using first 5.")
        uploaded_files = uploaded_files[:5]

# Build button
if st.button("🚀 Build FAQ", type="primary", use_container_width=True):
    if not domain_url and not uploaded_files:
        st.error("Please provide either a domain URL or upload files")
    else:
        with st.spinner("Building FAQs... This may take 60-90 seconds."):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Create spec
            try:
                style_enum = Style(style)
            except ValueError:
                style_enum = Style.CONCISE
            
            spec = IngestSpec(
                domain_url=domain_url if domain_url else None,
                file_urls=[],  # Files handled separately
                max_pages=max_pages,
                max_faqs=max_faqs,
                style=style_enum
            )
            
            # Build FAQ
            package = build_faq(spec, uploaded_files)
            
            if package:
                st.session_state.package = package
                st.success(f"✅ Generated {package.faq_count} FAQs!")
                st.rerun()

# Display results
if st.session_state.package:
    package = st.session_state.package
    
    st.header("📊 Results")
    
    # Statistics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total FAQs", package.faq_count)
    with col2:
        st.metric("Sources", package.total_sources)
    with col3:
        st.metric("Avg Confidence", f"{package.average_confidence:.1%}")
    with col4:
        if package.build_time_seconds:
            st.metric("Build Time", f"{package.build_time_seconds:.1f}s")
    
    # Preview
    st.subheader("Preview (First 5 FAQs)")
    
    for i, faq in enumerate(package.faqs[:5], 1):
        with st.expander(f"Q{i}: {faq.question}"):
            st.markdown(faq.answer_md)
            if faq.citations:
                st.caption("Sources: " + ", ".join(faq.citations[:3]))
            st.caption(f"Confidence: {faq.confidence:.1%}")
    
    # Downloads
    st.subheader("📥 Download")
    
    # Generate export content directly (no API call needed)
    from app.export import export_markdown, export_html, export_json, export_csv
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        md_content = export_markdown(package)
        st.download_button(
            "📄 Markdown",
            md_content.encode('utf-8'),
            file_name="faq.md",
            mime="text/markdown",
            use_container_width=True
        )
    
    with col2:
        html_content = export_html(package)
        st.download_button(
            "🌐 HTML",
            html_content.encode('utf-8'),
            file_name="faq.html",
            mime="text/html",
            use_container_width=True
        )
    
    with col3:
        json_content = export_json(package)
        st.download_button(
            "📋 JSON",
            json_content.encode('utf-8'),
            file_name="faq.json",
            mime="application/json",
            use_container_width=True
        )
    
    with col4:
        csv_content = export_csv(package)
        st.download_button(
            "📊 CSV",
            csv_content.encode('utf-8'),
            file_name="faq.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    # Full FAQ list
    st.subheader("All FAQs")
    
    for i, faq in enumerate(package.faqs, 1):
        st.markdown(f"### {i}. {faq.question}")
        st.markdown(faq.answer_md)
        if faq.citations:
            with st.expander("Sources"):
                for j, citation in enumerate(faq.citations, 1):
                    st.markdown(f"[{j}] {citation}")
        st.divider()
    
    # Build notes
    if package.build_notes:
        with st.expander("Build Notes"):
            st.text(package.build_notes)

# Footer
st.sidebar.markdown("---")
st.sidebar.markdown("### About")
st.sidebar.info(
    "AI FAQ Builder generates FAQs from websites and documents using "
    "RAG (Retrieval-Augmented Generation) and clustering techniques."
)

if __name__ == "__main__":
    pass

