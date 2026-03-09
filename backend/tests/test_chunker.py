"""Tests for the chunking service (backend/app/services/chunker.py)."""

from __future__ import annotations

import pytest

from app.config import settings
from app.services.chunker import chunk_text, chunk_text_adaptive


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _make_long_text(n_chars: int) -> str:
    """Generate a repeating text block of approximately *n_chars* characters."""
    sentence = (
        "The Retrieval-Augmented Generation pattern combines a retriever "
        "with a language model to ground answers in real documents. "
    )
    repeats = (n_chars // len(sentence)) + 1
    return (sentence * repeats)[:n_chars]


# ------------------------------------------------------------------
# chunk_text tests
# ------------------------------------------------------------------
class TestChunkText:
    """Tests for the default ``chunk_text`` function."""

    def test_chunks_within_configured_size(self) -> None:
        """Every chunk's character length must not exceed CHUNK_SIZE."""
        text = _make_long_text(5_000)
        chunks = chunk_text(text)
        for ch in chunks:
            assert len(ch["content"]) <= settings.CHUNK_SIZE

    def test_chunk_dict_schema(self) -> None:
        """Each chunk dict must contain content, chunk_index, token_count."""
        text = _make_long_text(2_000)
        chunks = chunk_text(text)
        for ch in chunks:
            assert "content" in ch
            assert "chunk_index" in ch
            assert "token_count" in ch
            assert isinstance(ch["content"], str)
            assert isinstance(ch["chunk_index"], int)
            assert isinstance(ch["token_count"], int)

    def test_chunk_indices_are_sequential(self) -> None:
        """chunk_index values must be 0, 1, 2, ..."""
        text = _make_long_text(3_000)
        chunks = chunk_text(text)
        for i, ch in enumerate(chunks):
            assert ch["chunk_index"] == i

    def test_token_count_positive(self) -> None:
        """Every non-empty chunk must have a positive token count."""
        text = _make_long_text(2_000)
        chunks = chunk_text(text)
        for ch in chunks:
            assert ch["token_count"] > 0

    def test_overlap_between_adjacent_chunks(self) -> None:
        """Adjacent chunks should share some overlapping text.

        With CHUNK_OVERLAP > 0 the tail of chunk *n* must appear at the
        start of chunk *n+1* (at least partially).
        """
        text = _make_long_text(5_000)
        chunks = chunk_text(text)
        assert len(chunks) >= 2, "Need at least two chunks for overlap test"

        found_overlap = False
        for i in range(len(chunks) - 1):
            current_tail = chunks[i]["content"][-settings.CHUNK_OVERLAP:]
            next_head = chunks[i + 1]["content"][: settings.CHUNK_OVERLAP * 2]
            # Check if some reasonable substring of the tail appears in the
            # beginning of the next chunk.
            overlap_snippet = current_tail[:20]  # first 20 chars of the tail
            if overlap_snippet in next_head:
                found_overlap = True
                break

        assert found_overlap, "No overlapping text found between adjacent chunks"

    def test_full_content_preserved(self) -> None:
        """The original text must be fully recoverable from chunks (modulo overlap)."""
        text = _make_long_text(3_000)
        chunks = chunk_text(text)
        # Every character of the source must appear in at least one chunk
        reconstructed = "".join(ch["content"] for ch in chunks)
        for segment in text.split("\n\n"):
            segment = segment.strip()
            if segment:
                assert segment in reconstructed or segment[:50] in reconstructed


# ------------------------------------------------------------------
# chunk_text_adaptive tests
# ------------------------------------------------------------------
class TestChunkTextAdaptive:
    """Tests for the adaptive ``chunk_text_adaptive`` function."""

    def test_short_doc_not_split(self) -> None:
        """Documents under 500 chars must be returned as a single chunk."""
        short = "A very brief document."
        chunks = chunk_text_adaptive(short)
        assert len(chunks) == 1
        assert chunks[0]["content"] == short
        assert chunks[0]["chunk_index"] == 0
        assert chunks[0]["token_count"] > 0

    def test_short_doc_boundary(self) -> None:
        """A 499-character document should not be split."""
        text = "x" * 499
        chunks = chunk_text_adaptive(text)
        assert len(chunks) == 1

    def test_medium_doc_uses_default_settings(self) -> None:
        """Documents between 500 and 50 000 chars use the default chunk size."""
        text = _make_long_text(5_000)
        chunks = chunk_text_adaptive(text)
        # Should produce multiple chunks bounded by the default CHUNK_SIZE
        assert len(chunks) > 1
        for ch in chunks:
            assert len(ch["content"]) <= settings.CHUNK_SIZE

    def test_long_doc_uses_larger_chunks(self) -> None:
        """Documents over 50 000 chars should use 768-char chunks."""
        text = _make_long_text(60_000)
        chunks = chunk_text_adaptive(text)
        assert len(chunks) > 1
        for ch in chunks:
            # Chunks should respect the larger 768-char limit
            assert len(ch["content"]) <= 768

    def test_long_doc_produces_fewer_chunks_than_default(self) -> None:
        """With larger chunks the adaptive method should produce fewer pieces."""
        text = _make_long_text(60_000)
        default_chunks = chunk_text(text)
        adaptive_chunks = chunk_text_adaptive(text)
        # 768 > 512, so adaptive should yield fewer (or equal) chunks
        assert len(adaptive_chunks) <= len(default_chunks)

    def test_adaptive_schema_matches(self) -> None:
        """Adaptive chunks must have the same dict schema as default chunks."""
        for length in (100, 5_000, 60_000):
            text = _make_long_text(length)
            chunks = chunk_text_adaptive(text)
            for ch in chunks:
                assert "content" in ch
                assert "chunk_index" in ch
                assert "token_count" in ch
