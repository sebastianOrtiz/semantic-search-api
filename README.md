# Semantic Search API

FastAPI service that ingests PDF and plain-text documents, chunks and embeds them with a local sentence-transformers model, and exposes a semantic similarity search endpoint backed by ChromaDB.

Part of the `sebasing.dev` portfolio -- deployed at `search.sebasing.dev`.

## Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.115 |
| Embeddings | sentence-transformers `all-MiniLM-L6-v2` (local, 384-dim, no API cost) |
| Vector store | ChromaDB (HTTP client, cosine similarity) |
| Metadata DB | PostgreSQL 16 (schema: `search`) |
| ORM | SQLAlchemy 2.0 async + asyncpg |
| File parsing | PyPDF2 (PDF), built-in (TXT) |

## Pipeline

```
Upload (PDF/TXT)
    |
    v
Validate (type, size)
    |
    v
Save metadata --> PostgreSQL (status=processing)
    |
    v
Parse (PyPDF2 / UTF-8 decode)
    |
    v
Chunk (sliding window, character-level)
    |
    v
Embed (all-MiniLM-L6-v2, 384-dim vectors)
    |
    v
Store vectors --> ChromaDB
    |
    v
Update PostgreSQL (status=indexed, chunk_count=N)
```

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/documents/upload` | Upload a PDF or TXT file |
| `GET` | `/api/v1/documents` | List all documents |
| `GET` | `/api/v1/documents/:id` | Get document by ID |
| `DELETE` | `/api/v1/documents/:id` | Delete document + vectors |
| `POST` | `/api/v1/search` | Semantic similarity search |
| `GET` | `/health` | Health check |

## Running

```bash
pip install -e ".[dev]" --break-system-packages
python -m uvicorn src.main:app --reload --port 8082
```

Prerequisites: PostgreSQL 16 on `localhost:5432`, ChromaDB on `localhost:8083`.

## Tests

45 tests.

```bash
pytest tests/ -v
pytest tests/ --cov=src --cov-report=html
```

## Design Decisions

| Decision | Rationale |
|---|---|
| Local embedding model | No external API dependency or cost. Fast and small (80 MB). |
| Character-level chunking | Simple and deterministic. Sentence-level adds complexity with minimal benefit for demo. |
| Startup migrations | Single stable schema -- raw DDL avoids Alembic dependency. |
| Cosine similarity | Standard for normalized sentence embeddings. |
| Lazy model loading | App starts and passes health checks while model downloads. |

## Part of sebasing.dev

| Project | Stack |
|---|---|
| [portfolio-web](../portfolio-web) | Next.js, TypeScript, Tailwind |
| [nexus-crm-api](../nexus-crm-api) | FastAPI, SQLAlchemy, PostgreSQL |
| [nexus-crm-dashboard](../nexus-crm-dashboard) | Angular, TypeScript, Tailwind |
| [event-driven-service](../event-driven-service) | Go, Gin, Redis Streams |
| **semantic-search-api** (this) | FastAPI, ChromaDB, sentence-transformers |

## License

MIT
