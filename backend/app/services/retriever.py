"""Retrieval service for RAG similarity search over document chunks."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.services.embedder import Embedder

logger = logging.getLogger(__name__)

_embedder = Embedder()


async def search(
    query: str,
    session: AsyncSession,
    top_k: int | None = None,
    threshold: float = 0.3,
    document_ids: list[int] | None = None,
) -> list[dict]:
    """Pure vector similarity search using pgvector cosine distance."""
    if not query or not query.strip():
        return []

    top_k = top_k if top_k is not None else settings.TOP_K
    query_embedding = _embedder.embed_text(query)
    embedding_str = str(query_embedding)

    doc_filter = ""
    params: dict = {
        "embedding": embedding_str,
        "threshold": threshold,
        "top_k": top_k,
    }

    if document_ids:
        doc_filter = "AND dc.document_id = ANY(:document_ids)"
        params["document_ids"] = document_ids

    sql = text(f"""
        SELECT
            dc.id,
            dc.content,
            dc.page_number,
            d.filename,
            1 - (dc.embedding <=> CAST(:embedding AS vector)) AS similarity_score
        FROM document_chunks dc
        JOIN documents d ON d.id = dc.document_id
        WHERE dc.embedding IS NOT NULL
          AND (1 - (dc.embedding <=> CAST(:embedding AS vector))) >= :threshold
          {doc_filter}
        ORDER BY similarity_score DESC
        LIMIT :top_k
    """)

    result = await session.execute(sql, params)
    rows = result.mappings().all()

    chunks = [
        {
            "id": row["id"],
            "content": row["content"],
            "page_number": row["page_number"],
            "filename": row["filename"],
            "similarity_score": float(row["similarity_score"]),
        }
        for row in rows
    ]

    logger.info(
        "Vector search for %r returned %d chunks (top_k=%d, threshold=%.2f)",
        query[:60],
        len(chunks),
        top_k,
        threshold,
    )

    return chunks


async def hybrid_search(
    query: str,
    session: AsyncSession,
    top_k: int | None = None,
    threshold: float = 0.3,
    document_ids: list[int] | None = None,
) -> list[dict]:
    """Hybrid search: 0.7 * vector similarity + 0.3 * full-text relevance."""
    if not query or not query.strip():
        return []

    top_k = top_k if top_k is not None else settings.TOP_K
    query_embedding = _embedder.embed_text(query)
    embedding_str = str(query_embedding)

    doc_filter = ""
    params: dict = {
        "embedding": embedding_str,
        "query": query,
        "threshold": threshold,
        "top_k": top_k,
    }

    if document_ids:
        doc_filter = "AND dc.document_id = ANY(:document_ids)"
        params["document_ids"] = document_ids

    sql = text(f"""
        SELECT
            dc.id,
            dc.content,
            dc.page_number,
            d.filename,
            (
                0.7 * (1 - (dc.embedding <=> CAST(:embedding AS vector)))
                + 0.3 * COALESCE(
                    ts_rank(
                        to_tsvector('english', dc.content),
                        plainto_tsquery('english', :query)
                    ),
                    0
                )
            ) AS similarity_score
        FROM document_chunks dc
        JOIN documents d ON d.id = dc.document_id
        WHERE dc.embedding IS NOT NULL
          AND (
                0.7 * (1 - (dc.embedding <=> CAST(:embedding AS vector)))
                + 0.3 * COALESCE(
                    ts_rank(
                        to_tsvector('english', dc.content),
                        plainto_tsquery('english', :query)
                    ),
                    0
                )
              ) >= :threshold
          {doc_filter}
        ORDER BY similarity_score DESC
        LIMIT :top_k
    """)

    result = await session.execute(sql, params)
    rows = result.mappings().all()

    chunks = [
        {
            "id": row["id"],
            "content": row["content"],
            "page_number": row["page_number"],
            "filename": row["filename"],
            "similarity_score": float(row["similarity_score"]),
        }
        for row in rows
    ]

    logger.info(
        "Hybrid search for %r returned %d chunks (top_k=%d, threshold=%.2f)",
        query[:60],
        len(chunks),
        top_k,
        threshold,
    )

    return chunks
