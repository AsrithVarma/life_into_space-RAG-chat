"""Document ingestion service.

Orchestrates the full pipeline:
  1. Receive raw file bytes and filename.
  2. Detect file type by extension and parse the document.
  3. Chunk the extracted text.
  4. Batch-embed the chunks.
  5. Persist the Document and its DocumentChunks in a single transaction.
  6. Update the document status to 'ready' on success, 'failed' on error.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import DocumentChunk
from app.models.document import Document
from app.services.chunker import chunk_text, chunk_text_adaptive
from app.services.embedder import Embedder
from app.utils.parsers import parse_file

logger = logging.getLogger(__name__)


async def ingest_document(
    session: AsyncSession,
    file_bytes: bytes,
    filename: str,
    title: str | None = None,
) -> Document:
    """Run the full ingestion pipeline for a single file.

    Parameters
    ----------
    session:
        An active SQLAlchemy async session (caller manages the
        outermost transaction via ``get_db_session``).
    file_bytes:
        Raw bytes of the uploaded file.
    filename:
        Original filename (used to detect type and stored on the record).
    title:
        Optional human-readable title. Defaults to *filename* if not given.

    Returns
    -------
    Document
        The persisted ``Document`` ORM instance with status 'ready' or
        'failed'.
    """

    # ------------------------------------------------------------------
    # 1. Create the Document row in 'processing' state
    # ------------------------------------------------------------------
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    doc = Document(
        filename=filename,
        file_type=ext,
        file_size_bytes=len(file_bytes),
        title=title or filename,
        status="processing",
    )
    session.add(doc)
    # Flush to generate doc.id so we can reference it for chunks.
    await session.flush()

    try:
        # ----------------------------------------------------------
        # 2. Parse
        # ----------------------------------------------------------
        logger.info("Parsing document %s (id=%s)", filename, doc.id)
        parsed = parse_file(file_bytes, filename)
        text: str = parsed["text"]
        file_metadata: dict[str, Any] = parsed.get("metadata", {})

        if not text.strip():
            raise ValueError("Parsed document contains no extractable text.")

        # Store parser metadata on the document row.
        doc.metadata_ = file_metadata

        # ----------------------------------------------------------
        # 3. Chunk
        # ----------------------------------------------------------
        logger.info("Chunking document %s (id=%s)", filename, doc.id)
        try:
            chunks = chunk_text_adaptive(text)
        except Exception:
            chunks = chunk_text(text)

        if not chunks:
            raise ValueError("Chunking produced zero chunks.")

        logger.info(
            "Document %s produced %d chunks", filename, len(chunks)
        )

        # ----------------------------------------------------------
        # 4. Embed
        # ----------------------------------------------------------
        logger.info("Embedding %d chunks for document %s", len(chunks), filename)
        _embedder = Embedder()
        chunk_texts = [c["content"] for c in chunks]
        embeddings = _embedder.embed_batch(chunk_texts)

        # ----------------------------------------------------------
        # 5. Persist chunks
        # ----------------------------------------------------------
        for idx, (chunk_data, embedding) in enumerate(
            zip(chunks, embeddings)
        ):
            token_count = chunk_data.get(
                "token_count", len(chunk_data["content"].split())
            )
            page_number = chunk_data.get("page_number")
            chunk_meta = {
                k: v
                for k, v in chunk_data.items()
                if k not in ("content", "token_count", "page_number", "chunk_index")
            }

            db_chunk = DocumentChunk(
                document_id=doc.id,
                chunk_index=idx,
                content=chunk_data["content"],
                page_number=page_number,
                token_count=token_count,
                embedding=embedding,
                metadata_=chunk_meta if chunk_meta else None,
            )
            session.add(db_chunk)

        # ----------------------------------------------------------
        # 6. Mark success
        # ----------------------------------------------------------
        doc.status = "ready"
        await session.commit()
        logger.info(
            "Document %s (id=%s) ingested successfully with %d chunks",
            filename,
            doc.id,
            len(chunks),
        )

    except Exception:
        await session.rollback()
        # Re-create doc in failed state
        doc_failed = Document(
            filename=filename,
            file_type=ext,
            file_size_bytes=len(file_bytes),
            title=title or filename,
            status="failed",
        )
        session.add(doc_failed)
        await session.commit()
        logger.exception(
            "Ingestion failed for document %s", filename
        )
        return doc_failed

    return doc


async def get_document_with_chunk_count(
    session: AsyncSession,
    document_id: int,
) -> dict[str, Any] | None:
    """Return a document dict including its chunk count, or None."""
    stmt = (
        select(
            Document,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .where(Document.id == document_id)
        .group_by(Document.id)
    )
    result = await session.execute(stmt)
    row = result.first()
    if row is None:
        return None

    doc, chunk_count = row
    return _doc_to_dict(doc, chunk_count)


async def list_documents(session: AsyncSession) -> list[dict[str, Any]]:
    """Return all documents with their chunk counts."""
    stmt = (
        select(
            Document,
            func.count(DocumentChunk.id).label("chunk_count"),
        )
        .outerjoin(DocumentChunk, DocumentChunk.document_id == Document.id)
        .group_by(Document.id)
        .order_by(Document.upload_date.desc())
    )
    result = await session.execute(stmt)
    return [_doc_to_dict(doc, cnt) for doc, cnt in result.all()]


async def delete_document(
    session: AsyncSession,
    document_id: int,
) -> bool:
    """Delete a document and all associated chunks.

    Returns True if the document existed and was deleted, False otherwise.
    """
    stmt = select(Document).where(Document.id == document_id)
    result = await session.execute(stmt)
    doc = result.scalar_one_or_none()
    if doc is None:
        return False

    await session.delete(doc)
    await session.flush()
    return True


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _doc_to_dict(doc: Document, chunk_count: int) -> dict[str, Any]:
    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "file_size_bytes": doc.file_size_bytes,
        "title": doc.title,
        "status": doc.status,
        "upload_date": doc.upload_date,
        "chunk_count": chunk_count,
    }
