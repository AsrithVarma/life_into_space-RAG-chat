"""Tests for the retriever service (backend/app/services/retriever.py).

All tests mock the database session and embedder so they run without a live
PostgreSQL/pgvector instance.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.retriever import hybrid_search, search


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
EXPECTED_KEYS = {"id", "content", "page_number", "filename", "similarity_score"}

FAKE_EMBEDDING = [0.1] * 384


def _make_row(
    id: int = 1,
    content: str = "sample chunk text",
    page_number: int | None = 1,
    filename: str = "report.pdf",
    similarity_score: float = 0.85,
) -> dict:
    """Return a dict that mimics a database row mapping."""
    return {
        "id": id,
        "content": content,
        "page_number": page_number,
        "filename": filename,
        "similarity_score": similarity_score,
    }


def _build_mock_session(rows: list[dict]) -> AsyncMock:
    """Create a mock AsyncSession whose execute() returns *rows*.

    The mock chains ``result.mappings().all()`` to yield the given rows.
    """
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_mappings = MagicMock()
    mock_mappings.all.return_value = rows
    mock_result.mappings.return_value = mock_mappings
    mock_session.execute.return_value = mock_result
    return mock_session


# ------------------------------------------------------------------
# search() tests
# ------------------------------------------------------------------
class TestSearch:
    """Tests for ``search()``."""

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_returns_list_of_dicts_with_correct_keys(
        self, mock_embedder: MagicMock
    ) -> None:
        """search() must return a list of dicts with the expected keys."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        rows = [_make_row(), _make_row(id=2, content="another chunk")]
        session = _build_mock_session(rows)

        results = await search("what is machine learning?", session)

        assert isinstance(results, list)
        assert len(results) == 2
        for item in results:
            assert isinstance(item, dict)
            assert set(item.keys()) == EXPECTED_KEYS

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_similarity_scores_are_floats(
        self, mock_embedder: MagicMock
    ) -> None:
        """Every similarity_score in the result must be a Python float."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        rows = [_make_row(similarity_score=0.92)]
        session = _build_mock_session(rows)

        results = await search("test query", session)

        assert all(isinstance(r["similarity_score"], float) for r in results)

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_threshold_is_passed_to_query(
        self, mock_embedder: MagicMock
    ) -> None:
        """The threshold value must reach the SQL parameters."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await search("query", session, threshold=0.7)

        # Inspect the params dict passed to session.execute
        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["threshold"] == 0.7

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_document_ids_filter(
        self, mock_embedder: MagicMock
    ) -> None:
        """When document_ids is provided, it must appear in the SQL params."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await search("query", session, document_ids=[10, 20])

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["document_ids"] == [10, 20]

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_no_document_ids_omits_filter(
        self, mock_embedder: MagicMock
    ) -> None:
        """When document_ids is None, 'document_ids' must NOT be in params."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await search("query", session, document_ids=None)

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert "document_ids" not in params

    @pytest.mark.asyncio
    async def test_empty_query_returns_empty_list(self) -> None:
        """An empty or whitespace-only query must return [] immediately."""
        session = _build_mock_session([])

        assert await search("", session) == []
        assert await search("   ", session) == []
        # session.execute should never have been called
        session.execute.assert_not_called()

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_top_k_defaults_to_settings(
        self, mock_embedder: MagicMock
    ) -> None:
        """When top_k is None, the value from settings.TOP_K is used."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        with patch("app.services.retriever.settings") as mock_settings:
            mock_settings.TOP_K = 7
            await search("query", session, top_k=None)

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["top_k"] == 7

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_custom_top_k(
        self, mock_embedder: MagicMock
    ) -> None:
        """An explicit top_k overrides the settings default."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await search("query", session, top_k=3)

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["top_k"] == 3

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_embeds_query_text(
        self, mock_embedder: MagicMock
    ) -> None:
        """search() must call embedder.embed_text with the user's query."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await search("what is deep learning?", session)

        mock_embedder.embed_text.assert_called_once_with("what is deep learning?")


# ------------------------------------------------------------------
# hybrid_search() tests
# ------------------------------------------------------------------
class TestHybridSearch:
    """Tests for ``hybrid_search()``."""

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_returns_list_of_dicts_with_correct_keys(
        self, mock_embedder: MagicMock
    ) -> None:
        """hybrid_search() must return dicts with the expected keys."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        rows = [_make_row(similarity_score=0.75)]
        session = _build_mock_session(rows)

        results = await hybrid_search("explain transformers", session)

        assert isinstance(results, list)
        assert len(results) == 1
        assert set(results[0].keys()) == EXPECTED_KEYS

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_query_text_passed_as_param(
        self, mock_embedder: MagicMock
    ) -> None:
        """The raw query string must be forwarded for full-text ranking."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await hybrid_search("neural networks overview", session)

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["query"] == "neural networks overview"

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_document_ids_filter(
        self, mock_embedder: MagicMock
    ) -> None:
        """document_ids filter must propagate to the SQL parameters."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await hybrid_search("query", session, document_ids=[5])

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["document_ids"] == [5]

    @pytest.mark.asyncio
    async def test_empty_query_returns_empty_list(self) -> None:
        """An empty query must short-circuit and return []."""
        session = _build_mock_session([])

        assert await hybrid_search("", session) == []
        assert await hybrid_search("   ", session) == []
        session.execute.assert_not_called()

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_threshold_is_passed_to_query(
        self, mock_embedder: MagicMock
    ) -> None:
        """The threshold must be included in the SQL parameters."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        session = _build_mock_session([])

        await hybrid_search("query", session, threshold=0.5)

        call_args = session.execute.call_args
        params = call_args[0][1] if len(call_args[0]) > 1 else call_args[1]
        assert params["threshold"] == 0.5

    @pytest.mark.asyncio
    @patch("app.services.retriever.embedder")
    async def test_multiple_results_ordering_preserved(
        self, mock_embedder: MagicMock
    ) -> None:
        """Results must preserve the order returned by the database."""
        mock_embedder.embed_text.return_value = FAKE_EMBEDDING
        rows = [
            _make_row(id=1, similarity_score=0.95),
            _make_row(id=2, similarity_score=0.80),
            _make_row(id=3, similarity_score=0.60),
        ]
        session = _build_mock_session(rows)

        results = await hybrid_search("ranking test", session)

        assert [r["id"] for r in results] == [1, 2, 3]
        assert results[0]["similarity_score"] > results[-1]["similarity_score"]
