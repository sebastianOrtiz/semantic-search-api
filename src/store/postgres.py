"""
PostgreSQL data access layer for document metadata.

Uses SQLAlchemy 2.0 async engine + session for all queries.  The async
session is provided via dependency injection from ``src/api/router.py``,
keeping this module free of request-scoped concerns.
"""

import logging
from collections.abc import AsyncGenerator
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import settings
from src.models.document import Document

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# Engine and session factory (module-level singletons)
# ------------------------------------------------------------------

_engine = create_async_engine(
    str(settings.DATABASE_URL),
    echo=settings.DEBUG,
    pool_pre_ping=True,
)

AsyncSessionFactory = async_sessionmaker(
    bind=_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Async generator that yields a database session and ensures it is closed.

    Intended for use as a FastAPI dependency::

        @router.get("/documents")
        async def list_documents(session: AsyncSession = Depends(get_session)):
            ...
    """
    async with AsyncSessionFactory() as session:
        yield session


# ------------------------------------------------------------------
# CRUD operations
# ------------------------------------------------------------------


async def create_document(session: AsyncSession, document: Document) -> Document:
    """
    Persist a new document metadata record.

    Args:
        session: Active database session.
        document: Unsaved ``Document`` ORM instance.

    Returns:
        The saved ``Document`` instance (same object, now tracked by the session).
    """
    session.add(document)
    await session.commit()
    await session.refresh(document)
    logger.debug("Created document id=%s filename=%s", document.id, document.filename)
    return document


async def get_document(session: AsyncSession, document_id: UUID) -> Document | None:
    """
    Fetch a single document by its primary key.

    Args:
        session: Active database session.
        document_id: UUID of the document to fetch.

    Returns:
        The ``Document`` instance, or ``None`` if not found.
    """
    result = await session.execute(select(Document).where(Document.id == document_id))
    return result.scalar_one_or_none()


async def list_documents(session: AsyncSession) -> list[Document]:
    """
    Return all documents ordered by creation date descending.

    Args:
        session: Active database session.

    Returns:
        List of all ``Document`` rows, newest first.
    """
    result = await session.execute(
        select(Document).order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


async def update_document_status(
    session: AsyncSession,
    document_id: UUID,
    status: str,
    chunk_count: int | None = None,
) -> None:
    """
    Update the processing status (and optionally the chunk count) of a document.

    Args:
        session: Active database session.
        document_id: UUID of the document to update.
        status: New status value — one of ``"processing"``, ``"indexed"``, ``"failed"``.
        chunk_count: If provided, also sets the ``chunk_count`` column.
    """
    values: dict = {"status": status}
    if chunk_count is not None:
        values["chunk_count"] = chunk_count

    await session.execute(
        update(Document).where(Document.id == document_id).values(**values)
    )
    await session.commit()
    logger.debug(
        "Updated document id=%s status=%s chunk_count=%s",
        document_id,
        status,
        chunk_count,
    )


async def delete_document(session: AsyncSession, document_id: UUID) -> bool:
    """
    Delete a document metadata record.

    Args:
        session: Active database session.
        document_id: UUID of the document to delete.

    Returns:
        ``True`` if a row was deleted, ``False`` if no row matched.
    """
    document = await get_document(session, document_id)
    if document is None:
        return False
    await session.delete(document)
    await session.commit()
    logger.debug("Deleted document id=%s", document_id)
    return True
