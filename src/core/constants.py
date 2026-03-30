"""
Application-wide constants.

These values are intentionally NOT configurable via environment variables because
they represent fixed domain rules (e.g., collection naming) or sensible hard
limits that should never be overridden per deployment.  Operational tunables
(chunk size, overlap, model name) live in ``src/core/config.py``.
"""

# ChromaDB collection name for all document chunks
COLLECTION_NAME: str = "documents"

# Maximum allowed file size for uploads (10 MB)
MAX_FILE_SIZE: int = 10 * 1024 * 1024

# File extensions accepted by the upload endpoint
ALLOWED_FILE_TYPES: list[str] = ["pdf", "txt"]
