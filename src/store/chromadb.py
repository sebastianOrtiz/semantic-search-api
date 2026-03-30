"""
ChromaDB vector store client.

Wraps the official ``chromadb`` HTTP client and exposes a small, focused
interface for adding, searching, and deleting document chunks.

Design note: A thin wrapper class (rather than bare module functions) is
justified here because the ChromaDB client and collection object are stateful
resources that benefit from encapsulation and lazy initialisation.
"""

import logging
from typing import Any

import chromadb  # type: ignore[import-untyped]
from chromadb import Collection

from src.core.config import settings
from src.core.constants import COLLECTION_NAME

logger = logging.getLogger(__name__)


class ChromaStore:
    """
    Thin wrapper around ChromaDB's HTTP client.

    Maintains a single ``chromadb.HttpClient`` instance and lazily
    retrieves (or creates) the target collection on first access.

    Usage::

        store = ChromaStore()
        store.add_documents("doc-uuid", chunks, embeddings, metadatas)
        results = store.search(query_embedding, top_k=5)
    """

    def __init__(self) -> None:
        self._client: chromadb.HttpClient | None = None
        self._collection: Collection | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """
        Open the connection to ChromaDB and ensure the collection exists.

        Call this once during application startup.  Subsequent calls are
        idempotent.
        """
        if self._client is not None:
            return
        logger.info(
            "Connecting to ChromaDB at %s:%s",
            settings.CHROMADB_HOST,
            settings.CHROMADB_PORT,
        )
        self._client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT,
        )
        self._collection = self._get_or_create_collection(COLLECTION_NAME)
        logger.info("ChromaDB connected, collection '%s' ready", COLLECTION_NAME)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def add_documents(
        self,
        doc_id: str,
        chunks: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]],
    ) -> None:
        """
        Persist document chunks with their embeddings into ChromaDB.

        Each chunk is stored with a unique ID derived from the document ID
        and its position index (``<doc_id>_chunk_<n>``).

        Args:
            doc_id: UUID string of the parent document.
            chunks: List of text chunks to store.
            embeddings: Pre-computed float vectors, one per chunk.
            metadatas: Arbitrary metadata dicts, one per chunk.  Must include
                at least ``document_id`` so search results can be traced back.

        Raises:
            RuntimeError: If ``connect()`` has not been called.
        """
        collection = self._require_collection()
        ids = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]

        collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
        )
        logger.debug("Added %d chunks for document %s", len(chunks), doc_id)

    def search(
        self,
        query_embedding: list[float],
        top_k: int,
        filter_doc_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Find the most similar chunks to ``query_embedding``.

        Args:
            query_embedding: The query vector to compare against stored chunks.
            top_k: Maximum number of results to return.
            filter_doc_ids: If provided, restrict results to chunks belonging
                to these document UUIDs.

        Returns:
            The raw ChromaDB query result dict containing ``ids``,
            ``documents``, ``metadatas``, and ``distances``.

        Raises:
            RuntimeError: If ``connect()`` has not been called.
        """
        collection = self._require_collection()

        where: dict[str, Any] | None = None
        if filter_doc_ids:
            if len(filter_doc_ids) == 1:
                where = {"document_id": {"$eq": filter_doc_ids[0]}}
            else:
                where = {"document_id": {"$in": filter_doc_ids}}

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        logger.debug(
            "ChromaDB search returned %d results (top_k=%d)",
            len(results.get("ids", [[]])[0]),
            top_k,
        )
        return results  # type: ignore[return-value]

    def delete_document(self, doc_id: str) -> None:
        """
        Remove all chunks belonging to the given document from ChromaDB.

        Args:
            doc_id: UUID string of the document whose chunks should be deleted.

        Raises:
            RuntimeError: If ``connect()`` has not been called.
        """
        collection = self._require_collection()
        collection.delete(where={"document_id": {"$eq": doc_id}})
        logger.debug("Deleted all chunks for document %s from ChromaDB", doc_id)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_or_create_collection(self, name: str) -> Collection:
        """Return an existing collection or create it if it does not exist."""
        assert self._client is not None  # noqa: S101 — guaranteed by connect()
        return self._client.get_or_create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )

    def _require_collection(self) -> Collection:
        """
        Return the collection or raise if ``connect()`` was never called.

        Raises:
            RuntimeError: When the store has not been initialised.
        """
        if self._collection is None:
            raise RuntimeError("ChromaStore not connected — call connect() at startup")
        return self._collection


# Module-level singleton used by services.
chroma_store = ChromaStore()
