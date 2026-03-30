"""
Domain exceptions used across the service layer.

Routers catch these and convert them to appropriate HTTP responses, keeping
business logic free of any FastAPI-specific concerns.
"""


class NotFoundError(Exception):
    """Raised when a requested resource does not exist."""


class ProcessingError(Exception):
    """Raised when document parsing, chunking, or embedding fails."""


class UnsupportedFileTypeError(Exception):
    """Raised when an uploaded file type is not in ALLOWED_FILE_TYPES."""


class FileTooLargeError(Exception):
    """Raised when an uploaded file exceeds MAX_FILE_SIZE."""
