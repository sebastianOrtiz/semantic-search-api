"""
Lightweight startup migrations for the search schema.

Runs DDL directly via SQLAlchemy text() instead of Alembic because this
service has a single, stable schema that does not require versioned migration
history.  This keeps the operational footprint minimal — no ``alembic upgrade
head`` step needed in the Docker entrypoint.

If the schema evolves significantly in the future, migrating to Alembic is
straightforward since the ORM models are already in place.
"""

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

logger = logging.getLogger(__name__)

_CREATE_SCHEMA_SQL = "CREATE SCHEMA IF NOT EXISTS search;"

_CREATE_DOCUMENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS search.documents (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    filename    VARCHAR(512) NOT NULL,
    file_type   VARCHAR(10)  NOT NULL,
    file_size   INTEGER      NOT NULL,
    chunk_count INTEGER      NOT NULL DEFAULT 0,
    status      VARCHAR(20)  NOT NULL DEFAULT 'processing',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
"""


async def run_migrations(connection: AsyncConnection) -> None:
    """
    Create the ``search`` schema and ``documents`` table if they do not exist.

    This is idempotent — safe to run on every application startup.

    Args:
        connection: An open async SQLAlchemy connection obtained from the engine
            via ``async with engine.begin() as conn``.
    """
    logger.info("Running startup migrations for schema 'search' …")

    await connection.execute(text(_CREATE_SCHEMA_SQL))
    await connection.execute(text(_CREATE_DOCUMENTS_TABLE_SQL))

    logger.info("Migrations complete — schema 'search' and table 'documents' are ready")
