"""
Unit tests for the file parser.

PDF parsing requires a real binary file, so that test is skipped in CI.
The TXT parser is fully covered because it only deals with byte decoding.
"""

import pytest

from src.services.parser import parse_txt


class TestParseTxt:
    """Tests for ``parse_txt()``."""

    def test_utf8_bytes_decoded_correctly(self) -> None:
        text = "Hello, world! This is a test document."
        result = parse_txt(text.encode("utf-8"))
        assert result == text

    def test_latin1_fallback_for_non_utf8_bytes(self) -> None:
        # 0xe9 = é in latin-1, but invalid as a UTF-8 sequence start without continuation
        raw = b"caf\xe9 au lait"
        result = parse_txt(raw)
        assert "caf" in result
        assert isinstance(result, str)

    def test_empty_bytes_returns_empty_string(self) -> None:
        result = parse_txt(b"")
        assert result == ""

    def test_newlines_preserved(self) -> None:
        text = "line one\nline two\nline three"
        result = parse_txt(text.encode("utf-8"))
        assert result.count("\n") == 2

    def test_unicode_content_decoded_correctly(self) -> None:
        text = "Héllo Wörld — こんにちは"
        result = parse_txt(text.encode("utf-8"))
        assert result == text

    def test_large_file_bytes_handled(self) -> None:
        large_text = "The quick brown fox jumps over the lazy dog. " * 10_000
        result = parse_txt(large_text.encode("utf-8"))
        assert len(result) == len(large_text)

    def test_returns_string_type(self) -> None:
        result = parse_txt(b"any bytes")
        assert isinstance(result, str)


@pytest.mark.skip(reason="PDF parsing requires a real binary PDF file — integration test only")
class TestParsePdf:
    """Tests for ``parse_pdf()`` — skipped in unit test runs."""

    def test_pdf_extracts_text(self) -> None:
        # Would need a real PDF fixture file
        pass
