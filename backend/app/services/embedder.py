"""Embedding service using sentence-transformers (all-MiniLM-L6-v2).

Provides a singleton ``Embedder`` that loads the model once and exposes
``embed_text`` / ``embed_batch`` helpers.  Embeddings are always L2-normalised
so they can be compared with cosine *or* inner-product similarity.
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from app.config import settings

if TYPE_CHECKING:
    pass


class Embedder:
    """Singleton wrapper around a SentenceTransformer model.

    The model is loaded lazily on first use and is guaranteed to run on
    CPU even when a CUDA device is present, keeping memory usage predictable
    for a backend service.
    """

    _instance: Embedder | None = None
    _lock: threading.Lock = threading.Lock()

    # ------------------------------------------------------------------
    # Singleton
    # ------------------------------------------------------------------
    def __new__(cls) -> Embedder:
        if cls._instance is None:
            with cls._lock:
                # Double-checked locking
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._model = None  # type: ignore[attr-defined]
                    cls._instance = instance
        return cls._instance

    # ------------------------------------------------------------------
    # Lazy model loading
    # ------------------------------------------------------------------
    @property
    def model(self) -> SentenceTransformer:
        """Return the loaded SentenceTransformer, initialising on first access."""
        if self._model is None:
            device = "cpu"  # Force CPU - works everywhere without CUDA
            self._model = SentenceTransformer(
                settings.EMBEDDING_MODEL, device=device
            )
        return self._model

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def embed_text(self, text: str) -> list[float]:
        """Embed a single piece of text and return a normalised vector.

        Parameters
        ----------
        text:
            The input string to embed.

        Returns
        -------
        list[float]
            A 384-dimensional normalised embedding vector.
        """
        embedding: np.ndarray = self.model.encode(
            text,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return embedding.tolist()

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of texts in batches and return normalised vectors.

        Parameters
        ----------
        texts:
            A list of input strings to embed.

        Returns
        -------
        list[list[float]]
            A list of 384-dimensional normalised embedding vectors,
            one per input text.
        """
        if not texts:
            return []

        embeddings: np.ndarray = self.model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return embeddings.tolist()


# Module-level convenience instance.
embedder = Embedder()
