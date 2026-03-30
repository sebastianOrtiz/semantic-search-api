"""
Pydantic schemas for the search request and response contract.

The ``SearchRequest`` is a JSON body accepted by ``POST /api/v1/search``.
``SearchResponse`` is the ranked list of matching chunks returned to the caller.
"""

from src.schemas.common import CamelModel


class SearchRequest(CamelModel):
    """
    Payload for a semantic search query.

    Attributes:
        query: Free-text query that will be embedded and compared against stored
            chunk embeddings.
        top_k: Maximum number of results to return.  Defaults to 5.
        document_ids: Optional allow-list of document UUIDs.  When provided,
            the search is scoped to only those documents.
    """

    query: str
    top_k: int = 5
    document_ids: list[str] | None = None


class SearchResult(CamelModel):
    """
    A single matching chunk with its relevance score and provenance metadata.

    Attributes:
        chunk_text: The raw text of the matching chunk.
        score: Similarity score in the range [0, 1].  Higher is more similar.
        document_id: UUID of the parent document as a string.
        document_filename: Original filename of the parent document.
        metadata: Arbitrary key/value pairs attached to this chunk at index
            time (e.g. ``chunk_index``, ``page_number``).
    """

    chunk_text: str
    score: float
    document_id: str
    document_filename: str
    metadata: dict


class SearchResponse(CamelModel):
    """
    Ranked list of chunks matching the query.

    Attributes:
        results: Ordered list of matching chunks, most similar first.
        query: The original query text echoed back for display purposes.
        total: Number of results returned (≤ ``top_k``).
    """

    results: list[SearchResult]
    query: str
    total: int
