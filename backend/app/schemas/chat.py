"""Pydantic schemas for chat and conversation endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    """Request body for creating a new conversation."""

    title: str | None = Field(
        default=None,
        description="Optional title for the conversation.",
    )


class ConversationResponse(BaseModel):
    """Representation of a conversation returned by the API."""

    id: int
    title: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    """Representation of a single conversation message."""

    id: int
    conversation_id: int
    role: str
    content: str
    sources: dict[str, Any] | list[Any] | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatMessage(BaseModel):
    """WebSocket input message from the client."""

    message: str = Field(..., description="The user's chat message.")
    document_ids: list[int] | None = Field(
        default=None,
        description="Optional list of document IDs to restrict retrieval to.",
    )
