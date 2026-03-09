"""Document management endpoints: upload, list, delete."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session
from app.schemas.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.ingestor import (
    delete_document,
    get_document_with_chunk_count,
    ingest_document,
    list_documents,
)
from app.utils.parsers import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/documents", tags=["documents"])

# 50 MB upload limit.
MAX_FILE_SIZE_BYTES: int = 50 * 1024 * 1024


# ------------------------------------------------------------------
# POST  /api/documents/upload
# ------------------------------------------------------------------

@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload a document for ingestion",
)
async def upload_document(
    file: UploadFile,
    session: AsyncSession = Depends(get_db_session),
) -> DocumentUploadResponse:
    """Accept a multipart file upload, validate it, and run the ingestion
    pipeline.  Returns 202 with the document ID and initial status.

    Accepted types: PDF, DOCX, TXT, MD, HTML, CSV.
    Maximum size: 50 MB.
    """

    # --- Validate filename / extension ---
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required.",
        )

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file type: '.{ext}'. "
                f"Accepted: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            ),
        )

    # --- Read and validate size ---
    file_bytes = await file.read()

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the maximum allowed size of {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB.",
        )

    if len(file_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # --- Ingest ---
    try:
        doc = await ingest_document(
            session=session,
            file_bytes=file_bytes,
            filename=file.filename,
        )
    except Exception as exc:
        logger.exception("Upload failed for %s", file.filename)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {exc}",
        ) from exc

    return DocumentUploadResponse(
        id=doc.id,
        filename=doc.filename,
        status=doc.status,
        message=(
            "Document ingested successfully."
            if doc.status == "ready"
            else "Document accepted but ingestion encountered an error."
        ),
    )


# ------------------------------------------------------------------
# GET  /api/documents
# ------------------------------------------------------------------

@router.get(
    "",
    response_model=DocumentListResponse,
    summary="List all documents",
)
async def list_all_documents(
    session: AsyncSession = Depends(get_db_session),
) -> DocumentListResponse:
    """Return every document with its status and chunk count."""
    docs = await list_documents(session)
    return DocumentListResponse(
        documents=[DocumentResponse(**d) for d in docs],
        total=len(docs),
    )


# ------------------------------------------------------------------
# GET  /api/documents/{document_id}
# ------------------------------------------------------------------

@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Get a single document",
)
async def get_document(
    document_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Return a single document by ID with its chunk count."""
    doc = await get_document_with_chunk_count(session, document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with id {document_id} not found.",
        )
    return DocumentResponse(**doc)


# ------------------------------------------------------------------
# DELETE  /api/documents/{document_id}
# ------------------------------------------------------------------

@router.delete(
    "/{document_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a document and its chunks",
)
async def remove_document(
    document_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Delete a document and all of its associated chunks."""
    deleted = await delete_document(session, document_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document with id {document_id} not found.",
        )
    return {"detail": f"Document {document_id} deleted successfully."}
