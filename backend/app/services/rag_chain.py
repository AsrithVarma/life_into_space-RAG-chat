"""RAG chain orchestrator.

Ties together retrieval, prompt building, and generation into a single
async generator that the chat endpoint can stream to the client.
"""

from __future__ import annotations

import logging
from typing import Any, AsyncGenerator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, ConversationMessage
from app.services.generator import generate_stream
from app.services.retriever import search
from app.utils.prompts import build_system_prompt

logger = logging.getLogger(__name__)

# Number of past conversation turns (user+assistant pairs) to include.
_HISTORY_TURNS = 3
_HISTORY_MESSAGES = _HISTORY_TURNS * 2  # 6 messages


async def run_rag_chain(
    conversation_id: int,
    user_message: str,
    session: AsyncSession,
    document_ids: list[int] | None = None,
) -> AsyncGenerator[tuple[str, Any], None]:
    """Execute the full RAG pipeline for a single user message.

    This is an async generator that yields ``(type, data)`` tuples
    suitable for streaming over a WebSocket:

    1. ``("sources", [...])``  -- list of source chunk dicts (sent first)
    2. ``("token", "...")``    -- one per generated token
    3. ``("done", "...")``     -- the full concatenated response

    Side effects
    -------------
    - Saves the user message to the ``conversation_messages`` table.
    - Saves the complete assistant response (with sources) once
      generation finishes.

    Parameters
    ----------
    conversation_id:
        ID of the conversation this message belongs to.
    user_message:
        The latest message from the user.
    session:
        An active async database session.  The caller is responsible for
        committing (the ``get_db_session`` dependency handles this).
    document_ids:
        Optional list of document IDs to restrict retrieval scope.
    """

    # ------------------------------------------------------------------
    # 1. Verify the conversation exists
    # ------------------------------------------------------------------
    conv = await session.get(Conversation, conversation_id)
    if conv is None:
        raise ValueError(f"Conversation {conversation_id} not found.")

    # ------------------------------------------------------------------
    # 2. Load conversation history (last N messages)
    # ------------------------------------------------------------------
    history_stmt = (
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at.desc())
        .limit(_HISTORY_MESSAGES)
    )
    result = await session.execute(history_stmt)
    history_rows = list(reversed(result.scalars().all()))

    # Build chat history as role/content pairs for the LLM.
    # Strip source citations from old assistant messages to keep the
    # history clean and avoid confusing the model with stale context.
    chat_history: list[dict[str, str]] = []
    for msg in history_rows:
        content = msg.content
        # Truncate very long historical messages to save context budget.
        if len(content) > 2000:
            content = content[:2000] + "..."
        chat_history.append({"role": msg.role, "content": content})

    # ------------------------------------------------------------------
    # 3. Retrieve relevant chunks
    # ------------------------------------------------------------------
    try:
        chunks = await search(
            query=user_message,
            session=session,
            document_ids=document_ids,
        )
    except Exception:
        logger.exception("Retrieval failed for conversation %d", conversation_id)
        chunks = []

    # Build source dicts for the client.
    source_list: list[dict[str, Any]] = [
        {
            "id": chunk["id"],
            "content": chunk["content"][:300],  # truncate for the WS message
            "filename": chunk.get("filename", ""),
            "page_number": chunk.get("page_number"),
            "score": round(chunk.get("similarity_score", 0.0), 4),
        }
        for chunk in chunks
    ]

    # Yield sources first so the frontend can display them immediately.
    yield ("sources", source_list)

    # ------------------------------------------------------------------
    # 4. Build system prompt with context
    # ------------------------------------------------------------------
    prompt_chunks: list[dict[str, Any]] = [
        {
            "content": chunk["content"],
            "filename": chunk.get("filename", "unknown"),
            "page_number": chunk.get("page_number"),
            "score": chunk.get("similarity_score"),
        }
        for chunk in chunks
    ]
    system_prompt = build_system_prompt(prompt_chunks)

    logger.debug(
        "System prompt length: %d chars, %d chunks included",
        len(system_prompt),
        len(prompt_chunks),
    )

    # ------------------------------------------------------------------
    # 5. Save the user message to the database
    # ------------------------------------------------------------------
    user_msg = ConversationMessage(
        conversation_id=conversation_id,
        role="user",
        content=user_message,
    )
    session.add(user_msg)
    await session.flush()

    # ------------------------------------------------------------------
    # 6. Prepare messages for the LLM (history + current user message)
    # ------------------------------------------------------------------
    llm_messages: list[dict[str, str]] = list(chat_history)
    llm_messages.append({"role": "user", "content": user_message})

    # ------------------------------------------------------------------
    # 7. Stream tokens from the generator
    # ------------------------------------------------------------------
    full_response_parts: list[str] = []

    async for token in generate_stream(system_prompt, llm_messages):
        full_response_parts.append(token)
        yield ("token", token)

    full_response = "".join(full_response_parts)

    # ------------------------------------------------------------------
    # 8. Save the assistant response with source references
    # ------------------------------------------------------------------
    assistant_msg = ConversationMessage(
        conversation_id=conversation_id,
        role="assistant",
        content=full_response,
        sources=source_list if source_list else None,
    )
    session.add(assistant_msg)
    await session.flush()

    # Update conversation title if it's the first exchange and has no title.
    if conv.title is None and full_response:
        # Use the first 80 characters of the user message as the title.
        conv.title = user_message[:80].strip() or "New conversation"
        await session.flush()

    # ------------------------------------------------------------------
    # 9. Signal completion
    # ------------------------------------------------------------------
    yield ("done", full_response)
