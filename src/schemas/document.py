"""
Pydantic schemas for the Document resource.

These are the data transfer objects that cross the HTTP boundary.  They are
intentionally decoupled from the ORM model so that the API contract can evolve
independently of the persistence layer.
"""

from datetime import datetime
from uuid import UUID

from src.schemas.common import CamelModel


class DocumentResponse(CamelModel):
    """
    Full document representation returned to clients.

    Serialised as camelCase JSON — e.g. ``file_size`` becomes ``fileSize``.
    """

    id: UUID
    filename: str
    file_type: str
    file_size: int
    chunk_count: int
    status: str
    created_at: datetime


class DocumentListResponse(CamelModel):
    """Envelope wrapping a list of documents returned by ``GET /documents``."""

    items: list[DocumentResponse]
    total: int
