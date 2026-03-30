"""
Text chunking utilities.

Splits a long document string into overlapping fixed-size chunks suitable
for embedding.  Overlapping chunks prevent meaningful sentences near a chunk
boundary from being semantically isolated.

Design note: A pure function with no class wrapping keeps this module trivially
testable and reusable from any context.
"""

import logging

logger = logging.getLogger(__name__)


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50,
) -> list[str]:
    """
    Split ``text`` into overlapping chunks of at most ``chunk_size`` characters.

    The sliding window advances by ``chunk_size - overlap`` characters on each
    step.  Chunks that contain only whitespace are discarded.

    Args:
        text: The full document text to split.
        chunk_size: Maximum number of characters per chunk.  Must be > 0.
        overlap: Number of characters shared between consecutive chunks.
            Must be >= 0 and < ``chunk_size``.

    Returns:
        An ordered list of non-empty text chunks.

    Raises:
        ValueError: If ``chunk_size`` <= 0 or ``overlap`` >= ``chunk_size``.

    Examples:
        >>> chunks = chunk_text("Hello world " * 100, chunk_size=20, overlap=5)
        >>> all(len(c) <= 20 for c in chunks)
        True
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be > 0, got {chunk_size}")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            f"overlap must be >= 0 and < chunk_size ({chunk_size}), got {overlap}"
        )

    if not text or not text.strip():
        return []

    step = chunk_size - overlap
    chunks: list[str] = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk)
        start += step

    logger.debug(
        "Chunked text: %d chars → %d chunks (size=%d, overlap=%d)",
        len(text),
        len(chunks),
        chunk_size,
        overlap,
    )
    return chunks
