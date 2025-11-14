# AI FAQ Builder

Automated FAQ generation from websites and documents using RAG (Retrieval-Augmented Generation) and AI clustering techniques.

## Features

- **Web Crawling**: Crawl websites (depth-1) and extract content
- **Document Parsing**: Support for PDF, Markdown, and HTML files
- **Smart Chunking**: Intelligent text splitting with overlap and metadata
- **Vector Search**: ChromaDB with OpenAI embeddings and caching
- **Question Generation**: LLM-based question proposal with quality scoring
- **Clustering**: KMeans clustering to group similar questions
- **RAG Answering**: Generate answers with citations from retrieved context
- **Multiple Exports**: Markdown, HTML (accordion widget), JSON, and CSV
- **Web UI**: Streamlit interface with real-time progress
- **REST API**: FastAPI endpoints for programmatic access

## Quick Start

### Prerequisites

- Python 3.11+
- OpenAI API key

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd AI-FAQ-Builder
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create `.env` file:
```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

4. Run the API server:
```bash
python -m app.api
```

5. Run the Streamlit UI (in another terminal):
```bash
streamlit run ui/app.py
```

## Usage

### Web UI

1. Open the Streamlit app (default: http://localhost:8501)
2. Choose input method: Domain URL, File Upload, or Both
3. Configure settings (style, max FAQs, etc.)
4. Click "Build FAQ"
5. Preview and download results

### API

#### Build FAQ

```bash
curl -X POST "http://localhost:8000/build_faq" \
  -H "Content-Type: application/json" \
  -d '{
    "spec": {
      "domain_url": "https://example.com/docs",
      "max_pages": 5,
      "max_faqs": 20,
      "style": "concise"
    }
  }'
```

#### Health Check

```bash
curl http://localhost:8000/health
```

## Architecture

```
[Streamlit UI]
     |
     v
[FastAPI /build_faq]
     |
     v
[Ingestion Layer]
  - Crawl/Parse (trafilatura, PyMuPDF, markdown)
  - Clean/Chunk (LangChain splitters)
     |
     v
[Vectorization]
  - Embed → ChromaDB (with caching)
     |
     v
[Question Generation]
  - LLM suggests candidate questions
     |
     v
[Clustering & Dedupe]
  - KMeans clustering
  - Cosine similarity deduplication
     |
     v
[Answering (RAG)]
  - Retrieve → Answer → Cite
     |
     v
[Export]
  - Markdown, HTML, JSON, CSV
```

## Configuration

Key environment variables (see `.env.example`):

- `OPENAI_API_KEY`: Your OpenAI API key (required)
- `OPENAI_MODEL`: Model for chat (default: `gpt-4o-mini`)
- `OPENAI_EMBEDDING_MODEL`: Embedding model (default: `text-embedding-3-small`)
- `MAX_PAGES`: Maximum pages to crawl (default: 5)
- `MAX_FAQS`: Maximum FAQs to generate (default: 20)
- `CHUNK_SIZE`: Text chunk size (default: 1000)
- `CHUNK_OVERLAP`: Chunk overlap (default: 200)
- `CACHE_ENABLED`: Enable caching (default: true)

## Docker Deployment

### Build and Run

```bash
docker build -t ai-faq-builder .
docker run -p 8000:8000 --env-file .env ai-faq-builder
```

### Docker Compose

```bash
docker-compose up -d
```

## Deployment Platforms

### Render

1. Connect your repository
2. Set environment variables
3. Deploy (uses Dockerfile)

### Railway

1. Create new project
2. Connect repository
3. Add environment variables
4. Deploy

### Fly.io

```bash
fly launch
fly secrets set OPENAI_API_KEY=your_key
fly deploy
```

## Project Structure

```
ai-faq-builder/
├── app/
│   ├── api.py           # FastAPI endpoints
│   ├── ingest.py        # Crawling and parsing
│   ├── chunk.py         # Chunking strategies
│   ├── vector.py        # ChromaDB operations
│   ├── pipeline.py       # Main orchestration
│   ├── export.py         # Export formats
│   ├── schemas.py        # Pydantic models
│   ├── prompts.py        # LLM prompts
│   ├── config.py         # Configuration
│   ├── utils.py          # Utilities
│   └── cache.py          # Caching layer
├── ui/
│   └── app.py           # Streamlit UI
├── tests/               # Unit tests
├── requirements.txt     # Dependencies
├── Dockerfile          # Docker build
└── README.md           # This file
```

## Testing

Run tests:

```bash
pytest tests/
```

## Limitations

- Single user session (no authentication)
- Crawls 1-5 pages (depth-1 only)
- Upload limit: 5 files
- Generates 10-25 FAQs total
- English language only

## Troubleshooting

### API Key Issues

- Ensure `OPENAI_API_KEY` is set in `.env`
- Check API key format (should start with `sk-`)

### ChromaDB Errors

- Clear `chroma_db/` directory if corrupted
- Check disk space

### Memory Issues

- Reduce `MAX_PAGES` and `MAX_FAQS`
- Process files individually

### Slow Performance

- Enable caching (`CACHE_ENABLED=true`)
- Use smaller chunk sizes
- Reduce `MAX_FAQS`

## License

MIT License

## Contributing

Contributions welcome! Please open an issue or submit a pull request.

## Disclaimer

This tool generates FAQs based on provided content. Always review and verify generated FAQs before publishing. Not intended for legal or medical advice.

