"""
Semantic search service.

Orchestrates the query pipeline:
1. Embed the query string using the local model.
2. Query ChromaDB for the most similar chunk vectors.
3. Enrich results with document metadata from PostgreSQL.
4. Return a ranked ``SearchResponse``.

The search service is intentionally kept small — it delegates each
responsibility to the appropriate collaborator.
"""

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas.search import SearchRequest, SearchResponse, SearchResult
from src.services.embedder import get_embedder
from src.store.chromadb import chroma_store
from src.store.postgres import get_document

logger = logging.getLogger(__name__)


async def semantic_search(
    session: AsyncSession,
    request: SearchRequest,
) -> SearchResponse:
    """
    Execute a semantic similarity search against the document corpus.

    Args:
        session: Active async database session used to look up document metadata.
        request: Validated ``SearchRequest`` containing the query text, result
            limit, and optional document filter.

    Returns:
        A ``SearchResponse`` with ranked matching chunks.
    """
    logger.info(
        "Semantic search — query='%s' top_k=%d filter_doc_ids=%s",
        request.query[:80],
        request.top_k,
        request.document_ids,
    )

    # ------------------------------------------------------------------
    # Step 1: Embed the query
    # ------------------------------------------------------------------
    embedder = get_embedder()
    [query_vector] = embedder.embed([request.query])

    # ------------------------------------------------------------------
    # Step 2: Search ChromaDB
    # ------------------------------------------------------------------
    raw = chroma_store.search(
        query_embedding=query_vector,
        top_k=request.top_k,
        filter_doc_ids=request.document_ids,
    )

    # ChromaDB returns batched results — index 0 is the first (only) query.
    ids: list[str] = raw.get("ids", [[]])[0]
    documents: list[str] = raw.get("documents", [[]])[0]
    metadatas: list[dict] = raw.get("metadatas", [[]])[0]
    distances: list[float] = raw.get("distances", [[]])[0]

    if not ids:
        logger.debug("No results found for query='%s'", request.query[:80])
        return SearchResponse(results=[], query=request.query, total=0)

    # ------------------------------------------------------------------
    # Step 3: Enrich with PostgreSQL metadata (batch, not N+1)
    # ------------------------------------------------------------------
    # Collect unique document IDs from the Chroma results.
    doc_id_to_filename: dict[str, str] = {}
    unique_doc_ids: set[str] = {m.get("document_id", "") for m in metadatas}

    for doc_id_str in unique_doc_ids:
        if not doc_id_str:
            continue
        try:
            doc = await get_document(session, UUID(doc_id_str))
            doc_id_to_filename[doc_id_str] = doc.filename if doc else "Unknown"
        except Exception:
            doc_id_to_filename[doc_id_str] = "Unknown"

    # ------------------------------------------------------------------
    # Step 4: Build response objects
    # ------------------------------------------------------------------
    # ChromaDB uses cosine distance [0, 2] where 0 = identical.
    # Convert to similarity score [0, 1] where 1 = identical.
    results: list[SearchResult] = []
    for chunk_text, meta, distance in zip(documents, metadatas, distances, strict=False):
        doc_id_str = meta.get("document_id", "")
        score = max(0.0, 1.0 - distance / 2.0)

        results.append(
            SearchResult(
                chunk_text=chunk_text,
                score=round(score, 6),
                document_id=doc_id_str,
                document_filename=doc_id_to_filename.get(doc_id_str, "Unknown"),
                metadata={
                    k: v for k, v in meta.items() if k not in {"document_id", "document_filename"}
                },
            )
        )

    logger.info("Search returned %d results for query='%s'", len(results), request.query[:80])
    return SearchResponse(results=results, query=request.query, total=len(results))
