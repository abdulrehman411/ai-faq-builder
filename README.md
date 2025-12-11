# AI FAQ Builder

Automated FAQ generation from websites and documents using RAG (Retrieval-Augmented Generation) and AI clustering techniques.

## Features

- **Web Crawling**: Crawl websites (depth-1) and extract content
- **Document Parsing**: Support for PDF, Markdown, and HTML files
- **Smart Chunking**: Intelligent text splitting with overlap and metadata
- **Vector Search**: ChromaDB with Google Gemini embeddings and caching
- **Question Generation**: LLM-based question proposal with quality scoring
- **Clustering**: KMeans clustering to group similar questions
- **RAG Answering**: Generate answers with citations from retrieved context
- **Multiple Exports**: CSV, JSON, PDF, and embeddable HTML
- **Modern Web UI**: Standalone HTML/CSS/JS frontend (deployable on Netlify)
- **REST API**: FastAPI backend with comprehensive error handling

## Quick Start

### Prerequisites

- Python 3.9+ (3.11+ recommended)
- Google API key (for Gemini)
- Node.js (optional, for frontend build)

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
# Edit .env and add your GOOGLE_API_KEY
```

4. Run the API server:
```bash
python -m app.api
```
Backend runs on `http://localhost:8000`

5. Run the frontend (in another terminal):
```bash
cd frontend
python -m http.server 8080
```
Frontend runs on `http://localhost:8080`

## Usage

### Web UI

1. Open the frontend (default: http://localhost:8080)
2. Choose input method: URL or Upload Documents
3. Configure settings:
   - Number of questions (5-50)
   - Answer style (Concise, Detailed, Professional)
4. Click "Generate FAQs"
5. View results in accordion format
6. Export as CSV, JSON, or PDF
7. Generate embeddable HTML code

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
[Frontend (HTML/CSS/JS)]
     |
     v
[FastAPI Backend]
  - /build_faq (URL input)
  - /build_faq_upload (File upload)
  - /health (Health check)
     |
     v
[Ingestion Layer]
  - Crawl/Parse (trafilatura, PyMuPDF, unstructured)
  - Clean/Chunk (LangChain splitters)
     |
     v
[Vectorization]
  - Embed → ChromaDB (with caching)
  - Google Gemini embeddings
     |
     v
[Question Generation]
  - LLM suggests candidate questions
  - Quality scoring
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
  - CSV, JSON, PDF, Embeddable HTML
```

## Configuration

Key environment variables (see `.env.example`):

- `GOOGLE_API_KEY`: Your Google API key for Gemini (required)
- `GEMINI_MODEL`: Model for chat (default: `gemini-1.5-flash`, options: `gemini-1.5-flash` or `gemini-1.5-pro`)
- `GEMINI_EMBEDDING_MODEL`: Embedding model (default: `models/embedding-001`)
- `MAX_PAGES`: Maximum pages to crawl (default: 5)
- `MAX_FAQS`: Maximum FAQs to generate (default: 20)
- `CHUNK_SIZE`: Text chunk size (default: 1000)
- `CHUNK_OVERLAP`: Chunk overlap (default: 200)
- `CACHE_ENABLED`: Enable caching (default: true)

## Deployment

### Backend Deployment

#### Docker

```bash
docker build -t ai-faq-builder .
docker run -p 8000:8000 --env-file .env ai-faq-builder
```

#### Docker Compose

```bash
docker-compose up -d
```

#### Platform Options

- **Render**: Connect repository, set env vars, deploy
- **Railway**: Create project, connect repo, add env vars
- **Fly.io**: `fly launch && fly secrets set GOOGLE_API_KEY=your_key && fly deploy`
- **Heroku**: Use Procfile or Dockerfile

### Frontend Deployment

#### Netlify (Recommended)

1. Connect your GitHub repository
2. Set build directory to `frontend`
3. Add environment variable: `API_URL` (your backend URL)
4. Deploy!

The frontend is configured for Netlify with `netlify.toml`.

#### Other Static Hosting

- **Vercel**: Connect repo, set build directory to `frontend`
- **GitHub Pages**: Deploy `frontend` directory
- **Cloudflare Pages**: Connect repo, set build directory

See `frontend/README.md` for detailed deployment instructions.

## Project Structure

```
AI-FAQ-Builder/
├── app/                    # Backend (FastAPI)
│   ├── api.py             # FastAPI endpoints
│   ├── ingest.py          # Crawling and parsing
│   ├── chunk.py           # Chunking strategies
│   ├── vector.py          # ChromaDB operations
│   ├── pipeline.py        # Main orchestration
│   ├── export.py          # Export formats
│   ├── schemas.py         # Pydantic models
│   ├── prompts.py         # LLM prompts
│   ├── config.py          # Configuration
│   ├── utils.py           # Utilities
│   └── cache.py           # Caching layer
├── frontend/               # Frontend (HTML/CSS/JS)
│   ├── index.html         # Main HTML
│   ├── config.js          # Configuration
│   ├── build.js           # Netlify build script
│   ├── css/
│   │   └── styles.css     # Styling
│   └── js/
│       └── app.js         # Application logic
├── tests/                  # Unit tests
├── chroma_db/             # ChromaDB data
├── cache/                 # Cache directory
├── requirements.txt       # Python dependencies
├── Dockerfile            # Docker build
├── docker-compose.yml    # Docker Compose config
├── netlify.toml          # Netlify configuration
├── BACKEND_CONNECTION.md # Backend integration guide
├── QUOTA_ERROR_GUIDE.md  # API quota troubleshooting
└── README.md             # This file
```

## Testing

Run tests:

```bash
pytest tests/
```

## Limitations

- Crawls 1-5 pages (depth-1 only)
- Generates 5-50 FAQs (configurable)
- English language only
- Google Gemini API quota limits (see `QUOTA_ERROR_GUIDE.md`)

## Troubleshooting

### API Key Issues

- Ensure `GOOGLE_API_KEY` is set in `.env`
- Get your API key from [Google AI Studio](https://ai.google.dev/)
- Check that the API key is valid and has proper permissions

### Quota Errors

If you see "429 Quota Exceeded" errors:
- Free tier has very limited quota
- Wait for daily quota reset
- Upgrade to paid Google Cloud plan
- See `QUOTA_ERROR_GUIDE.md` for detailed solutions

### ChromaDB Errors

- Clear `chroma_db/` directory if corrupted
- Check disk space

### Frontend-Backend Connection

- Ensure backend is running on `http://localhost:8000`
- Check `frontend/config.js` for correct API URL
- See `BACKEND_CONNECTION.md` for integration details

### Memory Issues

- Reduce `MAX_PAGES` and `MAX_FAQS`
- Process files individually

### Slow Performance

- Enable caching (`CACHE_ENABLED=true`)
- Use smaller chunk sizes
- Reduce `MAX_FAQS`
- Embeddings are cached to reduce API calls

## Additional Documentation

- **Frontend Guide**: See `frontend/README.md` for frontend setup and deployment
- **Backend Connection**: See `BACKEND_CONNECTION.md` for API integration details
- **Quota Errors**: See `QUOTA_ERROR_GUIDE.md` for troubleshooting API quota issues

## License

MIT License

## Contributing

Contributions welcome! Please open an issue or submit a pull request.

## Disclaimer

This tool generates FAQs based on provided content. Always review and verify generated FAQs before publishing. Not intended for legal or medical advice.

