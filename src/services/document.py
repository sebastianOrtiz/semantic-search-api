"""
Document service — orchestrates the full ingestion pipeline.

Responsibilities (in order):
1. Save document metadata to PostgreSQL with ``status=processing``.
2. Parse raw file bytes (PDF or TXT) into plain text.
3. Split the text into overlapping chunks.
4. Generate embeddings for every chunk.
5. Store chunks + embeddings in ChromaDB.
6. Update PostgreSQL record to ``status=indexed`` with the final chunk count.

If any step fails, the PostgreSQL record is updated to ``status=failed`` so
the caller can surface a meaningful error to the user without leaving orphaned
records in a permanent ``processing`` limbo.
"""

import logging
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.constants import ALLOWED_FILE_TYPES, MAX_FILE_SIZE
from src.core.exceptions import (
    FileTooLargeError,
    NotFoundError,
    ProcessingError,
    UnsupportedFileTypeError,
)
from src.models.document import Document
from src.services.chunker import chunk_text
from src.services.embedder import get_embedder
from src.services.parser import parse_pdf, parse_txt
from src.store.chromadb import chroma_store
from src.store.postgres import (
    create_document,
    get_document,
    list_documents,
    update_document_status,
)
from src.store.postgres import (
    delete_document as pg_delete_document,
)

logger = logging.getLogger(__name__)


async def upload_document(
    session: AsyncSession,
    filename: str,
    file_bytes: bytes,
    file_type: str,
) -> Document:
    """
    Run the full ingestion pipeline for a single uploaded file.

    Args:
        session: Active async database session.
        filename: Original filename provided by the multipart upload.
        file_bytes: Raw content of the uploaded file.
        file_type: Extension without the dot — ``"pdf"`` or ``"txt"``.

    Returns:
        The saved ``Document`` ORM instance with ``status="indexed"``.

    Raises:
        FileTooLargeError: If ``len(file_bytes)`` exceeds ``MAX_FILE_SIZE``.
        UnsupportedFileTypeError: If ``file_type`` is not in ``ALLOWED_FILE_TYPES``.
        ProcessingError: If parsing, chunking, or embedding fails.
    """
    # ------------------------------------------------------------------
    # Step 0: Validate before touching the database
    # ------------------------------------------------------------------
    if len(file_bytes) > MAX_FILE_SIZE:
        raise FileTooLargeError(
            f"File size {len(file_bytes)} bytes exceeds the {MAX_FILE_SIZE // (1024*1024)} MB limit"
        )

    if file_type not in ALLOWED_FILE_TYPES:
        raise UnsupportedFileTypeError(
            f"File type '{file_type}' is not supported. Allowed: {ALLOWED_FILE_TYPES}"
        )

    # ------------------------------------------------------------------
    # Step 1: Save metadata to PostgreSQL (status=processing)
    # ------------------------------------------------------------------
    document = Document(
        id=uuid4(),
        filename=filename,
        file_type=file_type,
        file_size=len(file_bytes),
        chunk_count=0,
        status="processing",
    )
    document = await create_document(session, document)
    doc_id_str = str(document.id)
    logger.info("Document %s created — starting ingestion pipeline", doc_id_str)

    try:
        # ------------------------------------------------------------------
        # Step 2: Parse raw bytes → plain text
        # ------------------------------------------------------------------
        if file_type == "pdf":
            text = parse_pdf(file_bytes)
        else:
            text = parse_txt(file_bytes)

        if not text.strip():
            raise ProcessingError("Parsed document contains no text content")

        # ------------------------------------------------------------------
        # Step 3: Chunk the text
        # ------------------------------------------------------------------
        chunks = chunk_text(text, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
        if not chunks:
            raise ProcessingError("Text chunking produced no chunks")

        # ------------------------------------------------------------------
        # Step 4: Generate embeddings
        # ------------------------------------------------------------------
        embedder = get_embedder()
        embeddings = embedder.embed(chunks)

        # ------------------------------------------------------------------
        # Step 5: Store in ChromaDB
        # ------------------------------------------------------------------
        metadatas = [
            {
                "document_id": doc_id_str,
                "document_filename": filename,
                "chunk_index": i,
            }
            for i in range(len(chunks))
        ]
        chroma_store.add_documents(doc_id_str, chunks, embeddings, metadatas)

        # ------------------------------------------------------------------
        # Step 6: Update PostgreSQL — indexed
        # ------------------------------------------------------------------
        await update_document_status(session, document.id, "indexed", len(chunks))
        document.status = "indexed"
        document.chunk_count = len(chunks)
        logger.info("Document %s indexed successfully — %d chunks", doc_id_str, len(chunks))
        return document

    except Exception as exc:
        logger.error("Ingestion failed for document %s: %s", doc_id_str, exc, exc_info=True)
        await update_document_status(session, document.id, "failed")
        document.status = "failed"
        if isinstance(exc, ProcessingError | FileTooLargeError | UnsupportedFileTypeError):
            raise
        raise ProcessingError(f"Ingestion pipeline failed: {exc}") from exc


async def fetch_document(session: AsyncSession, document_id: UUID) -> Document:
    """
    Return a document by ID or raise ``NotFoundError``.

    Args:
        session: Active async database session.
        document_id: UUID of the document to fetch.

    Returns:
        The ``Document`` ORM instance.

    Raises:
        NotFoundError: If no document with ``document_id`` exists.
    """
    document = await get_document(session, document_id)
    if document is None:
        raise NotFoundError(f"Document {document_id} not found")
    return document


async def fetch_all_documents(session: AsyncSession) -> list[Document]:
    """
    Return all documents ordered by creation date (newest first).

    Args:
        session: Active async database session.

    Returns:
        List of all ``Document`` rows.
    """
    return await list_documents(session)


async def remove_document(session: AsyncSession, document_id: UUID) -> None:
    """
    Delete a document from both PostgreSQL and ChromaDB.

    Args:
        session: Active async database session.
        document_id: UUID of the document to delete.

    Raises:
        NotFoundError: If no document with ``document_id`` exists.
    """
    document = await get_document(session, document_id)
    if document is None:
        raise NotFoundError(f"Document {document_id} not found")

    # Remove vectors first — if this fails we still have the PG record
    # and can retry. If PG delete fails after Chroma succeeds the data
    # is inconsistent but the orphaned Chroma entries are harmless.
    doc_id_str = str(document_id)
    try:
        chroma_store.delete_document(doc_id_str)
    except Exception as exc:
        logger.warning("Could not delete ChromaDB entries for document %s: %s", doc_id_str, exc)

    await pg_delete_document(session, document_id)
    logger.info("Document %s deleted", doc_id_str)
