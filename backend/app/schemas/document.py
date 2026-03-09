"""Pydantic schemas for document endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    """Full representation of a document returned by the API."""

    id: int
    filename: str
    file_type: str
    file_size_bytes: int
    title: str | None = None
    status: str
    upload_date: datetime
    chunk_count: int = 0

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    """Wrapper for a list of documents."""

    documents: list[DocumentResponse]
    total: int


class DocumentUploadResponse(BaseModel):
    """Response returned immediately after a file upload is accepted."""

    id: int
    filename: str
    status: str = Field(
        default="processing",
        description="Will be 'processing' initially, then 'ready' or 'failed'.",
    )
    message: str = "Document accepted for processing."
