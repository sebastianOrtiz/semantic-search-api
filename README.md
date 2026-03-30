# Semantic Search API

FastAPI service that ingests PDF and plain-text documents, chunks and embeds them with a local `sentence-transformers` model, and exposes a semantic similarity search endpoint backed by ChromaDB.

Part of the `sebasing.dev` portfolio — deployed at `search.sebasing.dev`.

---

## Architecture

```
Client
  │
  ▼
FastAPI (port 8082)
  │
  ├── POST /api/v1/documents/upload
  │     │
  │     ├── parser.py       — PDF / TXT → plain text
  │     ├── chunker.py      — sliding window text splitter
  │     ├── embedder.py     — sentence-transformers (all-MiniLM-L6-v2, local)
  │     ├── ChromaDB        — store chunk vectors
  │     └── PostgreSQL      — store document metadata (schema: search)
  │
  ├── GET  /api/v1/documents
  ├── GET  /api/v1/documents/{id}
  ├── DELETE /api/v1/documents/{id}
  │
  ├── POST /api/v1/search
  │     │
  │     ├── embedder.py     — embed query
  │     ├── ChromaDB        — ANN search (cosine distance)
  │     └── PostgreSQL      — enrich results with filename metadata
  │
  └── GET  /health
```

### Ingestion pipeline (step by step)

```
Upload bytes
    │
    ▼
Validate (type, size)
    │
    ▼
Save metadata → PostgreSQL (status=processing)
    │
    ▼
Parse (PyPDF2 / UTF-8 decode)
    │
    ▼
Chunk text (sliding window, char-level)
    │
    ▼
Embed chunks (all-MiniLM-L6-v2, 384-dim vectors)
    │
    ▼
Store in ChromaDB (cosine collection)
    │
    ▼
Update PostgreSQL (status=indexed, chunk_count=N)
```

---

## Stack

| Layer | Technology |
|---|---|
| Web framework | FastAPI 0.115 |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (local, no API cost) |
| Vector store | ChromaDB (HTTP client) |
| Metadata DB | PostgreSQL 16 (schema: `search`) |
| ORM | SQLAlchemy 2.0 async + asyncpg |
| Validation | Pydantic v2 |
| File parsing | PyPDF2 (PDF), built-in (TXT) |

---

## API Endpoints

All responses are JSON with camelCase keys.

### `POST /api/v1/documents/upload`

Upload a PDF or TXT file (multipart/form-data).

**Request:** `multipart/form-data` with field `file`.

**Response `201`:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "filename": "paper.pdf",
  "fileType": "pdf",
  "fileSize": 204800,
  "chunkCount": 42,
  "status": "indexed",
  "createdAt": "2026-03-30T10:00:00Z"
}
```

### `GET /api/v1/documents`

List all documents.

**Response `200`:**
```json
{
  "items": [...],
  "total": 5
}
```

### `GET /api/v1/documents/{document_id}`

Fetch a single document by UUID.

### `DELETE /api/v1/documents/{document_id}`

Delete document metadata from PostgreSQL and all chunks from ChromaDB.

**Response:** `204 No Content`

### `POST /api/v1/search`

Run a semantic similarity search.

**Request:**
```json
{
  "query": "machine learning transformers",
  "topK": 5,
  "documentIds": null
}
```

**Response `200`:**
```json
{
  "results": [
    {
      "chunkText": "Transformer models have revolutionised NLP…",
      "score": 0.923,
      "documentId": "550e8400-…",
      "documentFilename": "paper.pdf",
      "metadata": { "chunkIndex": 7 }
    }
  ],
  "query": "machine learning transformers",
  "total": 1
}
```

### `GET /health`

```json
{ "status": "ok", "version": "0.1.0" }
```

---

## Running locally

### Prerequisites

- Python 3.12+
- PostgreSQL 16 running on `localhost:5432` with database `sebasing_dev`
- ChromaDB accessible on `localhost:8083` (mapped to internal port 8000)

### Setup

```bash
# 1. Clone and enter the directory
cd apps/semantic-search-api

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -e ".[dev]"

# 4. Configure environment
cp .env.example .env
# Edit .env — set CHROMADB_HOST=localhost and CHROMADB_PORT=8083 for local dev

# 5. Start the server
python -m uvicorn src.main:app --reload --port 8082
```

### Run tests

```bash
pytest tests/ -v
pytest tests/ --cov=src --cov-report=html
```

---

## Docker

```bash
docker build -t semantic-search-api .
docker run -p 8082:8082 --env-file .env semantic-search-api
```

---

## Design decisions and trade-offs

| Decision | Rationale |
|---|---|
| Local embedding model | Eliminates external API dependency and cost. `all-MiniLM-L6-v2` is fast and small (80 MB, 384-dim). |
| Character-level chunking | Simple and deterministic. Sentence-level splitting adds NLP complexity with minimal benefit for demo purposes. |
| Startup migrations (not Alembic) | Single stable schema — raw DDL is simpler and avoids an `alembic upgrade head` step in Docker. |
| ChromaDB cosine collection | Cosine similarity is standard for normalised sentence embeddings; inner product requires unit-normalised vectors. |
| Lightweight metadata in Postgres | Keeps structured query capabilities (list, filter, sort) without overloading ChromaDB's metadata layer. |
| Lazy model loading | Allows the app to start and pass health checks even when the model file is still downloading. |
