"""
SQLAlchemy ORM model for the ``search.documents`` table.

Each row represents a single uploaded file together with its processing
status.  The actual text chunks and their vector embeddings are stored in
ChromaDB; this table holds only the lightweight metadata required to list,
filter, and display documents without hitting the vector store.
"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared declarative base for all search-schema models."""


class Document(Base):
    """
    Metadata record for an uploaded document.

    Attributes:
        id: Primary key (UUID v4, generated in Python).
        filename: Original filename as supplied by the uploader.
        file_type: Extension without the leading dot — ``pdf`` or ``txt``.
        file_size: File size in bytes at upload time.
        chunk_count: Number of text chunks stored in ChromaDB after indexing.
            Defaults to 0 and is updated once indexing completes.
        status: Processing lifecycle — ``processing`` → ``indexed`` | ``failed``.
        created_at: UTC timestamp set automatically on insert.
    """

    __tablename__ = "documents"
    __table_args__ = {"schema": "search"}

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="processing")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
    )
