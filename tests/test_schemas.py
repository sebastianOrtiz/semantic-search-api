"""
Unit tests for Pydantic schemas.

Validates that:
- camelCase serialisation works correctly for API responses.
- SearchRequest defaults are applied.
- SearchResponse is built correctly from raw data.
- Invalid inputs are rejected with ValidationError.
"""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.schemas.document import DocumentListResponse, DocumentResponse
from src.schemas.search import SearchRequest, SearchResponse, SearchResult


class TestDocumentResponse:
    """Tests for ``DocumentResponse``."""

    def _make_response(self, **overrides) -> DocumentResponse:
        defaults = {
            "id": uuid4(),
            "filename": "sample.pdf",
            "file_type": "pdf",
            "file_size": 102400,
            "chunk_count": 12,
            "status": "indexed",
            "created_at": datetime.now(timezone.utc),
        }
        defaults.update(overrides)
        return DocumentResponse(**defaults)

    def test_fields_serialise_to_camel_case(self) -> None:
        response = self._make_response()
        data = response.model_dump(by_alias=True)
        assert "fileType" in data
        assert "fileSize" in data
        assert "chunkCount" in data
        assert "createdAt" in data

    def test_snake_case_keys_absent_when_by_alias(self) -> None:
        response = self._make_response()
        data = response.model_dump(by_alias=True)
        assert "file_type" not in data
        assert "file_size" not in data

    def test_snake_case_access_still_works(self) -> None:
        response = self._make_response(file_type="txt", chunk_count=5)
        assert response.file_type == "txt"
        assert response.chunk_count == 5

    def test_from_attributes_works_for_orm_like_object(self) -> None:
        """Simulates constructing a schema from an ORM model instance."""

        class FakeDocument:
            id = uuid4()
            filename = "report.txt"
            file_type = "txt"
            file_size = 4096
            chunk_count = 3
            status = "indexed"
            created_at = datetime.now(timezone.utc)

        response = DocumentResponse.model_validate(FakeDocument())
        assert response.filename == "report.txt"

    def test_missing_required_field_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            DocumentResponse(
                # missing: id, file_type, file_size, chunk_count, status, created_at
                filename="incomplete.pdf",
            )  # type: ignore[call-arg]


class TestDocumentListResponse:
    """Tests for ``DocumentListResponse``."""

    def test_empty_list(self) -> None:
        response = DocumentListResponse(items=[], total=0)
        assert response.total == 0
        assert response.items == []

    def test_total_field_in_camel_output(self) -> None:
        response = DocumentListResponse(items=[], total=0)
        data = response.model_dump(by_alias=True)
        assert "total" in data
        assert "items" in data


class TestSearchRequest:
    """Tests for ``SearchRequest``."""

    def test_default_top_k_is_five(self) -> None:
        request = SearchRequest(query="machine learning")
        assert request.top_k == 5

    def test_default_document_ids_is_none(self) -> None:
        request = SearchRequest(query="deep learning")
        assert request.document_ids is None

    def test_custom_top_k(self) -> None:
        request = SearchRequest(query="neural networks", top_k=10)
        assert request.top_k == 10

    def test_document_ids_accepted_as_list(self) -> None:
        ids = [str(uuid4()), str(uuid4())]
        request = SearchRequest(query="search", document_ids=ids)
        assert request.document_ids == ids

    def test_camel_case_input_parsed_correctly(self) -> None:
        """The Angular client will send camelCase JSON."""
        data = {"query": "test query", "topK": 3, "documentIds": None}
        request = SearchRequest.model_validate(data)
        assert request.top_k == 3

    def test_missing_query_raises_validation_error(self) -> None:
        with pytest.raises(ValidationError):
            SearchRequest(top_k=5)  # type: ignore[call-arg]


class TestSearchResult:
    """Tests for ``SearchResult``."""

    def _make_result(self, **overrides) -> SearchResult:
        defaults = {
            "chunk_text": "This is a sample chunk of text.",
            "score": 0.92,
            "document_id": str(uuid4()),
            "document_filename": "paper.pdf",
            "metadata": {"chunk_index": 0},
        }
        defaults.update(overrides)
        return SearchResult(**defaults)

    def test_camel_case_serialisation(self) -> None:
        result = self._make_result()
        data = result.model_dump(by_alias=True)
        assert "chunkText" in data
        assert "documentId" in data
        assert "documentFilename" in data

    def test_score_preserved(self) -> None:
        result = self._make_result(score=0.7531)
        assert result.score == 0.7531

    def test_metadata_dict_preserved(self) -> None:
        meta = {"chunk_index": 3, "page": 2}
        result = self._make_result(metadata=meta)
        assert result.metadata == meta


class TestSearchResponse:
    """Tests for ``SearchResponse``."""

    def test_empty_results(self) -> None:
        response = SearchResponse(results=[], query="nothing", total=0)
        assert response.total == 0
        assert response.results == []

    def test_query_echoed_back(self) -> None:
        response = SearchResponse(results=[], query="my search query", total=0)
        assert response.query == "my search query"

    def test_total_matches_results_length(self) -> None:
        results = [
            SearchResult(
                chunk_text=f"chunk {i}",
                score=0.9 - i * 0.1,
                document_id=str(uuid4()),
                document_filename="doc.pdf",
                metadata={"chunk_index": i},
            )
            for i in range(3)
        ]
        response = SearchResponse(results=results, query="test", total=len(results))
        assert response.total == 3
        assert len(response.results) == 3

    def test_camel_case_output(self) -> None:
        response = SearchResponse(results=[], query="q", total=0)
        data = response.model_dump(by_alias=True)
        assert "results" in data
        assert "query" in data
        assert "total" in data
