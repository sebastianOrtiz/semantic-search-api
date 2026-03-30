"""
File parsing utilities.

Supports PDF and plain-text files.  Each function accepts raw bytes and
returns a plain Python string so the rest of the pipeline stays format-agnostic.

Design note: Keeping parser functions as pure module-level callables (rather
than a class) follows KISS — there is no shared state and no benefit to
wrapping these in an object.
"""

import io
import logging

logger = logging.getLogger(__name__)


def parse_pdf(file_bytes: bytes) -> str:
    """
    Extract all text from a PDF file.

    Iterates over every page and concatenates the extracted text separated by
    newlines.  Pages that yield no text (e.g. scanned images) are silently
    skipped.

    Args:
        file_bytes: Raw bytes of the PDF file.

    Returns:
        A single string containing the text content of the entire document.

    Raises:
        ValueError: If the bytes cannot be parsed as a PDF.
    """
    try:
        # Import here to make the dependency optional during unit tests that
        # only exercise the txt parser.
        import PyPDF2  # type: ignore[import-untyped]
    except ImportError as exc:
        raise ImportError("PyPDF2 is required to parse PDF files") from exc

    reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
    pages: list[str] = []

    for page_num, page in enumerate(reader.pages):
        try:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text)
        except Exception:
            logger.warning("Could not extract text from PDF page %d — skipping", page_num)

    result = "\n".join(pages)
    logger.debug("Parsed PDF: %d pages, %d characters", len(reader.pages), len(result))
    return result


def parse_txt(file_bytes: bytes) -> str:
    """
    Decode a plain-text file from bytes to a Python string.

    Tries UTF-8 first, then falls back to latin-1 which is lossless for
    arbitrary byte sequences and never raises a ``UnicodeDecodeError``.

    Args:
        file_bytes: Raw bytes of the text file.

    Returns:
        The decoded text content.
    """
    try:
        text = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        logger.warning("File is not valid UTF-8, falling back to latin-1 decoding")
        text = file_bytes.decode("latin-1")

    logger.debug("Parsed TXT: %d characters", len(text))
    return text
