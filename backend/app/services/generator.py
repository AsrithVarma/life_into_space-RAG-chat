"""LLM generation service using Ollama's /api/chat endpoint.

Provides both streaming and non-streaming response generation through
Ollama's local LLM API.  The streaming variant yields individual tokens
as they arrive, making it suitable for real-time WebSocket streaming
in the chat endpoint.

Configuration
-------------
- ``OLLAMA_BASE_URL``, ``LLM_MODEL``, ``LLM_TEMPERATURE``, and
  ``LLM_NUM_CTX`` are read from ``app.config.settings``.
- A 120-second timeout is applied to all requests so that long generations
  do not hang the server indefinitely.
"""

from __future__ import annotations

import json
import logging
from typing import AsyncGenerator

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# Timeout for Ollama requests:
#   connect  = 10s  (waiting for TCP handshake)
#   read     = 120s (waiting for next chunk during streaming)
#   write    = 30s  (sending the request payload)
#   pool     = 10s  (waiting for a connection from the pool)
_TIMEOUT = httpx.Timeout(connect=10.0, read=120.0, write=30.0, pool=10.0)


async def generate_stream(
    system_prompt: str,
    messages: list[dict],
    model: str | None = None,
) -> AsyncGenerator[str, None]:
    """Stream tokens from Ollama's ``/api/chat`` endpoint.

    Builds the request payload with *system_prompt* prepended as a system
    message, followed by the provided *messages* (conversation history
    that already includes the latest user question).

    Parameters
    ----------
    system_prompt:
        The system-level instruction (RAG context, behavioural rules, etc.).
    messages:
        A list of message dicts, each with ``"role"`` (``"user"`` or
        ``"assistant"``) and ``"content"`` keys.  The caller is responsible
        for appending the current user question before calling this function.
    model:
        Ollama model tag to use.  Falls back to ``settings.LLM_MODEL``.

    Yields
    ------
    str
        Individual token strings as they arrive from Ollama.
    """
    model = model or settings.LLM_MODEL
    url = f"{settings.OLLAMA_BASE_URL}/api/chat"

    # Build the full messages list: system prompt first, then conversation.
    payload_messages: list[dict] = [
        {"role": "system", "content": system_prompt},
    ]
    payload_messages.extend(messages)

    payload = {
        "model": model,
        "messages": payload_messages,
        "stream": True,
        "options": {
            "temperature": settings.LLM_TEMPERATURE,
            "num_ctx": settings.LLM_NUM_CTX,
        },
    }

    logger.debug(
        "Ollama request: model=%s, messages=%d, temperature=%.2f",
        model,
        len(payload_messages),
        settings.LLM_TEMPERATURE,
    )

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            async with client.stream("POST", url, json=payload) as response:
                response.raise_for_status()

                async for raw_line in response.aiter_lines():
                    if not raw_line.strip():
                        continue

                    try:
                        data = json.loads(raw_line)
                    except json.JSONDecodeError:
                        logger.warning(
                            "Skipping non-JSON line from Ollama: %s",
                            raw_line[:200],
                        )
                        continue

                    # Ollama /api/chat streams JSON objects, each with a nested
                    # "message" -> "content" field containing the next token.
                    message = data.get("message")
                    if isinstance(message, dict):
                        token = message.get("content", "")
                        if token:
                            yield token

                    # Ollama signals completion with "done": true.
                    if data.get("done", False):
                        break

    except httpx.ConnectError:
        logger.error(
            "Cannot connect to Ollama at %s. Is the server running?",
            settings.OLLAMA_BASE_URL,
        )
        raise RuntimeError(
            f"Unable to connect to the Ollama LLM server at "
            f"{settings.OLLAMA_BASE_URL}. Please ensure Ollama is running."
        )

    except httpx.TimeoutException:
        logger.error("Ollama request timed out.")
        raise RuntimeError(
            "The LLM request timed out. "
            "Try a shorter question or check Ollama server status."
        )

    except httpx.HTTPStatusError as exc:
        logger.error(
            "Ollama returned HTTP %s: %s",
            exc.response.status_code,
            exc.response.text[:500],
        )
        raise RuntimeError(
            f"Ollama returned HTTP {exc.response.status_code}. "
            f"The model may not be available. "
            f"Run `ollama pull {model}` to download it."
        )

    except RuntimeError:
        # Re-raise our own RuntimeErrors without wrapping them again.
        raise

    except Exception as exc:
        logger.exception("Unexpected error during Ollama streaming request.")
        raise RuntimeError(
            "An unexpected error occurred while generating "
            "the response. Please check the server logs."
        ) from exc


async def generate(
    system_prompt: str,
    messages: list[dict],
    model: str | None = None,
) -> str:
    """Generate a complete (non-streaming) response from Ollama.

    This is a convenience wrapper that collects all tokens from
    :func:`generate_stream` and returns the concatenated result.

    Parameters
    ----------
    system_prompt:
        The system-level instruction.
    messages:
        Conversation history including the current user question.
    model:
        Ollama model tag (defaults to ``settings.LLM_MODEL``).

    Returns
    -------
    str
        The full generated response text.
    """
    parts: list[str] = []
    async for token in generate_stream(system_prompt, messages, model=model):
        parts.append(token)
    return "".join(parts)
