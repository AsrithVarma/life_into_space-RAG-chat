"""Chat endpoints: WebSocket streaming and REST conversation management."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, get_db_session
from app.models.conversation import Conversation, ConversationMessage
from app.schemas.chat import (
    ConversationCreate,
    ConversationResponse,
    MessageResponse,
)
from app.services.rag_chain import run_rag_chain

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


# ------------------------------------------------------------------
# WebSocket  /api/chat/ws/{conversation_id}
# ------------------------------------------------------------------

@router.websocket("/ws/{conversation_id}")
async def chat_websocket(
    websocket: WebSocket,
    conversation_id: int,
) -> None:
    """Stream RAG responses over a WebSocket connection.

    Protocol
    --------
    **Client sends** JSON messages:

    .. code-block:: json

        {"message": "user question", "document_ids": [1, 2]}

    ``document_ids`` is optional.

    **Server sends** JSON messages with a ``"type"`` field:

    - ``{"type": "sources", "data": [...]}``  -- retrieved source chunks
    - ``{"type": "token", "data": "..."}``    -- a single generated token
    - ``{"type": "done", "data": "..."}``     -- the full response text
    - ``{"type": "error", "data": "..."}``    -- error description
    """
    await websocket.accept()
    logger.info("WebSocket connected for conversation %d", conversation_id)

    try:
        while True:
            # Wait for the next message from the client.
            raw = await websocket.receive_text()

            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "data": "Invalid JSON payload.",
                })
                continue

            # Validate the incoming message.
            user_message = payload.get("message", "").strip()
            if not user_message:
                await websocket.send_json({
                    "type": "error",
                    "data": "Field 'message' is required and cannot be empty.",
                })
                continue

            document_ids: list[int] | None = payload.get("document_ids")

            # Run the RAG chain within a fresh database session.
            async with async_session_factory() as session:
                try:
                    async for event_type, event_data in run_rag_chain(
                        conversation_id=conversation_id,
                        user_message=user_message,
                        session=session,
                        document_ids=document_ids,
                    ):
                        await websocket.send_json({
                            "type": event_type,
                            "data": event_data,
                        })

                    # Commit the session after the full chain completes
                    # (user message + assistant response saved).
                    await session.commit()

                except ValueError as exc:
                    # Conversation not found, etc.
                    await session.rollback()
                    await websocket.send_json({
                        "type": "error",
                        "data": str(exc),
                    })

                except RuntimeError as exc:
                    # Generator / Ollama errors are raised as RuntimeError.
                    await session.rollback()
                    logger.error(
                        "Generation error for conversation %d: %s",
                        conversation_id,
                        str(exc),
                    )
                    await websocket.send_json({
                        "type": "error",
                        "data": str(exc),
                    })

                except Exception:
                    await session.rollback()
                    logger.exception(
                        "Error in RAG chain for conversation %d",
                        conversation_id,
                    )
                    await websocket.send_json({
                        "type": "error",
                        "data": "An internal error occurred while generating the response.",
                    })

    except WebSocketDisconnect:
        logger.info(
            "WebSocket disconnected for conversation %d", conversation_id
        )

    except Exception:
        logger.exception(
            "Unexpected WebSocket error for conversation %d", conversation_id
        )
        # Attempt to close cleanly; ignore errors if already closed.
        try:
            await websocket.close(code=1011)
        except Exception:
            pass


# ------------------------------------------------------------------
# REST  GET /api/chat/conversations
# ------------------------------------------------------------------

@router.get(
    "/conversations",
    response_model=list[ConversationResponse],
    summary="List all conversations",
)
async def list_conversations(
    session: AsyncSession = Depends(get_db_session),
) -> list[ConversationResponse]:
    """Return all conversations ordered by most recently updated."""
    stmt = select(Conversation).order_by(Conversation.updated_at.desc())
    result = await session.execute(stmt)
    conversations = result.scalars().all()
    return [ConversationResponse.model_validate(c) for c in conversations]


# ------------------------------------------------------------------
# REST  POST /api/chat/conversations
# ------------------------------------------------------------------

@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation",
)
async def create_conversation(
    body: ConversationCreate | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> ConversationResponse:
    """Create a new conversation with an optional title."""
    title = body.title if body else None
    conv = Conversation(title=title)
    session.add(conv)
    await session.flush()
    await session.refresh(conv)
    return ConversationResponse.model_validate(conv)


# ------------------------------------------------------------------
# REST  GET /api/chat/conversations/{conversation_id}/messages
# ------------------------------------------------------------------

@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageResponse],
    summary="Get message history for a conversation",
)
async def get_conversation_messages(
    conversation_id: int,
    session: AsyncSession = Depends(get_db_session),
) -> list[MessageResponse]:
    """Return all messages in a conversation, ordered chronologically."""
    # First verify the conversation exists.
    conv = await session.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found.",
        )

    stmt = (
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at.asc())
    )
    result = await session.execute(stmt)
    messages = result.scalars().all()
    return [MessageResponse.model_validate(m) for m in messages]
