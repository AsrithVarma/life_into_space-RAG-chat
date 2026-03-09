"""Tests for the embedding service (backend/app/services/embedder.py)."""

from __future__ import annotations

import math

import pytest

from app.services.embedder import Embedder, embedder


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------
@pytest.fixture(scope="module")
def emb() -> Embedder:
    """Return the module-level singleton embedder (model loaded once)."""
    return embedder


# ------------------------------------------------------------------
# Single-text embedding tests
# ------------------------------------------------------------------
class TestEmbedText:
    """Tests for ``embed_text``."""

    def test_output_dimensions(self, emb: Embedder) -> None:
        """all-MiniLM-L6-v2 must produce 384-dimensional vectors."""
        vec = emb.embed_text("The quick brown fox jumps over the lazy dog.")
        assert len(vec) == 384

    def test_output_is_list_of_floats(self, emb: Embedder) -> None:
        """Return type must be a plain Python list of floats."""
        vec = emb.embed_text("Hello world")
        assert isinstance(vec, list)
        assert all(isinstance(v, float) for v in vec)

    def test_l2_norm_is_unit(self, emb: Embedder) -> None:
        """Normalised embeddings must have L2 norm approximately 1.0."""
        vec = emb.embed_text("Testing normalisation of embeddings.")
        norm = math.sqrt(sum(v * v for v in vec))
        assert norm == pytest.approx(1.0, abs=1e-4)

    def test_different_texts_give_different_vectors(self, emb: Embedder) -> None:
        """Distinct inputs must produce distinct embeddings."""
        v1 = emb.embed_text("Apples are red.")
        v2 = emb.embed_text("The stock market crashed.")
        # At least some components should differ
        assert v1 != v2


# ------------------------------------------------------------------
# Batch embedding tests
# ------------------------------------------------------------------
class TestEmbedBatch:
    """Tests for ``embed_batch``."""

    def test_batch_returns_correct_count(self, emb: Embedder) -> None:
        """Number of output vectors must equal the number of input texts."""
        texts = [
            "First sentence.",
            "Second sentence.",
            "Third sentence.",
        ]
        vecs = emb.embed_batch(texts)
        assert len(vecs) == 3

    def test_batch_dimensions(self, emb: Embedder) -> None:
        """Every vector in the batch must be 384-dimensional."""
        texts = ["Alpha", "Beta", "Gamma", "Delta"]
        vecs = emb.embed_batch(texts)
        for vec in vecs:
            assert len(vec) == 384

    def test_batch_norms(self, emb: Embedder) -> None:
        """Every vector in the batch must be L2-normalised."""
        texts = ["One", "Two", "Three"]
        vecs = emb.embed_batch(texts)
        for vec in vecs:
            norm = math.sqrt(sum(v * v for v in vec))
            assert norm == pytest.approx(1.0, abs=1e-4)

    def test_empty_batch(self, emb: Embedder) -> None:
        """An empty input list must return an empty output list."""
        assert emb.embed_batch([]) == []

    def test_batch_matches_single(self, emb: Embedder) -> None:
        """Batch embedding of one text should match single embed_text."""
        text = "Consistency check between single and batch."
        single = emb.embed_text(text)
        batch = emb.embed_batch([text])
        assert len(batch) == 1
        for s, b in zip(single, batch[0]):
            assert s == pytest.approx(b, abs=1e-6)


# ------------------------------------------------------------------
# Singleton pattern test
# ------------------------------------------------------------------
class TestSingleton:
    """The Embedder must follow the singleton pattern."""

    def test_same_instance(self) -> None:
        """Two calls to ``Embedder()`` must return the same object."""
        a = Embedder()
        b = Embedder()
        assert a is b
