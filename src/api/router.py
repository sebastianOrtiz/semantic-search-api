"""
API router — all endpoints for the Semantic Search API.

Endpoints
---------
POST   /api/v1/documents/upload   — Upload and index a document
GET    /api/v1/documents          — List all documents
GET    /api/v1/documents/{id}     — Get a single document
DELETE /api/v1/documents/{id}     — Delete a document and its vectors
POST   /api/v1/search             — Semantic similarity search
GET    /health                    — Health check (mounted on the app directly)

Design:
- Routers are kept thin: validate input, call a service, return HTTP response.
- Domain exceptions from the service layer are converted to HTTP status codes here.
- Business logic lives exclusively in ``src/services/``.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.constants import ALLOWED_FILE_TYPES, MAX_FILE_SIZE
from src.core.exceptions import (
    FileTooLargeError,
    NotFoundError,
    ProcessingError,
    UnsupportedFileTypeError,
)
from src.schemas.document import DocumentListResponse, DocumentResponse
from src.schemas.search import SearchRequest, SearchResponse
from src.services.document import (
    fetch_all_documents,
    fetch_document,
    remove_document,
    upload_document,
)
from src.services.search import semantic_search
from src.store.postgres import get_session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1")


# ------------------------------------------------------------------
# Document endpoints
# ------------------------------------------------------------------


@router.post(
    "/documents/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a document",
    tags=["documents"],
)
async def upload_document_endpoint(
    file: UploadFile = File(..., description="PDF or TXT file, max 10 MB"),
    session: AsyncSession = Depends(get_session),
) -> DocumentResponse:
    """
    Upload a PDF or plain-text document, parse it, generate embeddings, and
    store the vectors in ChromaDB.

    Returns the document metadata record with ``status="indexed"`` on success,
    or ``status="failed"`` if the processing pipeline encountered an error.
    """
    # Resolve file extension
    filename = file.filename or "unnamed"
    file_ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if file_ext not in ALLOWED_FILE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"File type '{file_ext}' is not supported. Allowed: {ALLOWED_FILE_TYPES}",
        )

    file_bytes = await file.read()

    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {MAX_FILE_SIZE // (1024 * 1024)} MB limit",
        )

    try:
        document = await upload_document(session, filename, file_bytes, file_ext)
    except (FileTooLargeError, UnsupportedFileTypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except ProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return DocumentResponse.model_validate(document)


@router.get(
    "/documents",
    response_model=DocumentListResponse,
    summary="List all documents",
    tags=["documents"],
)
async def list_documents_endpoint(
    session: AsyncSession = Depends(get_session),
) -> DocumentListResponse:
    """Return all uploaded documents ordered by creation date (newest first)."""
    documents = await fetch_all_documents(session)
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in documents],
        total=len(documents),
    )


@router.get(
    "/documents/{document_id}",
    response_model=DocumentResponse,
    summary="Get a single document",
    tags=["documents"],
)
async def get_document_endpoint(
    document_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> DocumentResponse:
    """Return metadata for a single document by its UUID."""
    try:
        document = await fetch_document(session, document_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DocumentResponse.model_validate(document)


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a document",
    tags=["documents"],
)
async def delete_document_endpoint(
    document_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> None:
    """
    Delete a document's metadata from PostgreSQL and its vector chunks from ChromaDB.
    """
    try:
        await remove_document(session, document_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# ------------------------------------------------------------------
# Search endpoint
# ------------------------------------------------------------------


@router.post(
    "/search",
    response_model=SearchResponse,
    summary="Semantic similarity search",
    tags=["search"],
)
async def search_endpoint(
    request: SearchRequest,
    session: AsyncSession = Depends(get_session),
) -> SearchResponse:
    """
    Embed the query text and return the most semantically similar document chunks.

    Optionally filter results to a specific subset of documents by supplying
    ``documentIds`` in the request body.
    """
    if not request.query.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Query must not be empty",
        )
    if request.top_k < 1 or request.top_k > 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="top_k must be between 1 and 100",
        )

    return await semantic_search(session, request)
