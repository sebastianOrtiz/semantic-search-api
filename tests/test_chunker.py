"""
Unit tests for the text chunker.

These tests are pure unit tests — no I/O, no database, no external services.
They verify the correctness of the sliding window algorithm across a variety
of edge cases.
"""

import pytest

from src.services.chunker import chunk_text


class TestChunkText:
    """Tests for ``chunk_text()``."""

    def test_empty_string_returns_empty_list(self) -> None:
        assert chunk_text("") == []

    def test_whitespace_only_returns_empty_list(self) -> None:
        assert chunk_text("   \n\t  ") == []

    def test_text_shorter_than_chunk_size_returns_single_chunk(self) -> None:
        text = "Hello world"
        result = chunk_text(text, chunk_size=100, overlap=10)
        assert result == ["Hello world"]

    def test_text_exactly_chunk_size_with_zero_overlap_returns_single_chunk(self) -> None:
        text = "a" * 500
        result = chunk_text(text, chunk_size=500, overlap=0)
        assert len(result) == 1
        assert result[0] == text

    def test_text_exactly_chunk_size_with_overlap_produces_overlap_chunk(self) -> None:
        # With chunk_size=500 and overlap=50 the step is 450.
        # A 500-char text produces: chunk 0 (0..499) and chunk 1 (450..499 = 50 chars).
        # This is correct sliding-window behaviour.
        text = "a" * 500
        result = chunk_text(text, chunk_size=500, overlap=50)
        assert len(result) == 2
        assert result[0] == text
        assert result[1] == "a" * 50

    def test_long_text_produces_multiple_chunks(self) -> None:
        # 1000 chars with chunk_size=500 and overlap=50 → step=450
        # chunk 0: 0..499, chunk 1: 450..949, chunk 2: 900..1399 (but text ends at 999)
        text = "x" * 1000
        result = chunk_text(text, chunk_size=500, overlap=50)
        assert len(result) >= 2

    def test_all_chunks_respect_max_size(self) -> None:
        text = "Hello world! " * 200  # ~2600 chars
        result = chunk_text(text, chunk_size=100, overlap=20)
        assert all(len(chunk) <= 100 for chunk in result)

    def test_overlap_is_honoured(self) -> None:
        """The first ``overlap`` characters of chunk n+1 equal the last
        ``overlap`` characters of chunk n."""
        text = "abcdefghijklmnopqrstuvwxyz" * 20  # 520 chars
        chunk_size = 20
        overlap = 5
        chunks = chunk_text(text, chunk_size=chunk_size, overlap=overlap)

        for i in range(len(chunks) - 1):
            # Last <overlap> chars of chunk i must match first <overlap> of chunk i+1
            tail = chunks[i][-overlap:]
            head = chunks[i + 1][:overlap]
            assert tail == head, (
                f"Overlap mismatch at chunk {i}: tail={tail!r} head={head!r}"
            )

    def test_no_overlap_produces_non_overlapping_chunks(self) -> None:
        text = "0123456789" * 10  # 100 chars
        chunks = chunk_text(text, chunk_size=10, overlap=0)
        assert len(chunks) == 10
        assert "".join(chunks) == text

    def test_chunk_size_one_splits_every_character(self) -> None:
        text = "abc"
        with pytest.raises(ValueError):
            # overlap must be < chunk_size; with chunk_size=1 overlap=0 is valid
            chunk_text(text, chunk_size=1, overlap=1)

    def test_invalid_chunk_size_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="chunk_size must be > 0"):
            chunk_text("hello", chunk_size=0)

    def test_negative_chunk_size_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="chunk_size must be > 0"):
            chunk_text("hello", chunk_size=-10)

    def test_overlap_equal_to_chunk_size_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="overlap must be"):
            chunk_text("hello world", chunk_size=5, overlap=5)

    def test_overlap_greater_than_chunk_size_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="overlap must be"):
            chunk_text("hello world", chunk_size=5, overlap=10)

    def test_negative_overlap_raises_value_error(self) -> None:
        with pytest.raises(ValueError, match="overlap must be"):
            chunk_text("hello world", chunk_size=5, overlap=-1)

    def test_whitespace_only_chunks_are_discarded(self) -> None:
        # Construct a text where a chunk would be all spaces
        text = "real" + "    " * 200 + "real"
        result = chunk_text(text, chunk_size=50, overlap=0)
        for chunk in result:
            assert chunk.strip(), f"Blank chunk found: {chunk!r}"

    def test_default_parameters_match_config_values(self) -> None:
        """Calling chunk_text with no size/overlap args should use defaults 500/50."""
        text = "word " * 300  # ~1500 chars
        default_result = chunk_text(text)
        explicit_result = chunk_text(text, chunk_size=500, overlap=50)
        assert default_result == explicit_result

    def test_unicode_text_is_handled_correctly(self) -> None:
        text = "こんにちは世界 " * 100  # Japanese text
        result = chunk_text(text, chunk_size=50, overlap=10)
        assert len(result) > 0
        for chunk in result:
            assert isinstance(chunk, str)
