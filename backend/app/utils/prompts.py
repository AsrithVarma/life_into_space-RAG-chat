"""Prompt templates and builders for the RAG pipeline.

The system prompt instructs the LLM to:
- Answer ONLY using the provided context chunks.
- Cite source documents by filename (and page number when available).
- Clearly state when the answer cannot be found in the context.
- Provide structured, well-organised answers for technical questions.

The ``build_system_prompt`` function is the main entry point: it takes a list
of retrieved context chunk dicts and produces the final system prompt string
ready for the generator.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# System prompt template
# ---------------------------------------------------------------------------
# The {context} placeholder is replaced with formatted context chunks.

_SYSTEM_PROMPT_TEMPLATE = """\
You are a precise assistant for a Retrieval-Augmented Generation (RAG) system.

INSTRUCTIONS:
- Answer the user's question using ONLY the context chunks provided below.
- DO NOT use any outside knowledge. If the context does not contain the answer, \
respond with: "I could not find sufficient information in the provided documents \
to answer this question."
- Cite sources inline using the format (source: filename, page N) after each \
claim drawn from a chunk.
- If the question is technical, structure your response with headings, bullet \
points, or numbered steps for clarity.
- Be concise but thorough. Do not repeat chunks verbatim; synthesise and \
summarise the relevant information.
- Do not fabricate or guess. If the context is ambiguous, say so.

---

CONTEXT CHUNKS:

{context}

---

Answer the user's question using ONLY the context above. Cite sources."""

# ---------------------------------------------------------------------------
# Fallback prompt when no context is retrieved
# ---------------------------------------------------------------------------

_NO_CONTEXT_TEMPLATE = """\
You are a helpful assistant. The retrieval system did not find any relevant \
document chunks for the user's question.

Respond with:
"I could not find any relevant information in the uploaded documents to answer \
your question. Please try rephrasing your question or upload additional documents \
that may contain the answer."

Do not attempt to answer from your own knowledge."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def format_context_chunks(chunks: list[dict[str, Any]]) -> str:
    """Format a list of context chunk dicts into a readable string.

    Each chunk dict is expected to have at least:
    - ``content`` (str): the chunk text.
    - ``filename`` or ``document_name`` (str): source document filename.

    Optional keys:
    - ``page_number`` (int | None): the page in the source document.
    - ``chunk_index`` (int): zero-based chunk position.
    - ``score`` (float): retrieval similarity score.

    Parameters
    ----------
    chunks:
        Retrieved context chunks from the retriever.

    Returns
    -------
    str
        A formatted multi-chunk string ready for insertion into the
        system prompt template.
    """
    if not chunks:
        return "(No context documents were retrieved.)"

    formatted_parts: list[str] = []

    for i, chunk in enumerate(chunks, start=1):
        content = chunk.get("content", "").strip()
        if not content:
            continue

        # Support both "filename" and "document_name" keys.
        filename = chunk.get("filename") or chunk.get("document_name", "unknown")
        page_number = chunk.get("page_number")
        score = chunk.get("score")

        # Build the source annotation line.
        source_parts = [f"Source: {filename}"]
        if page_number is not None:
            source_parts.append(f"Page: {page_number}")
        if score is not None:
            source_parts.append(f"Relevance: {score:.4f}")

        header = f"[Chunk {i}] {' | '.join(source_parts)}"
        separator = "-" * len(header)
        formatted_parts.append(f"{header}\n{separator}\n{content}")

    return "\n\n".join(formatted_parts)


# ---------------------------------------------------------------------------
# Main builder
# ---------------------------------------------------------------------------

def build_system_prompt(
    chunks: list[dict[str, Any]],
    *,
    max_context_chars: int = 24_000,
) -> str:
    """Build the complete system prompt with formatted context.

    Parameters
    ----------
    chunks:
        A list of chunk dicts as returned by the retriever. Each dict
        should contain at minimum ``content`` and ``filename`` (or
        ``document_name``) keys.
    max_context_chars:
        Soft limit on the total character length of the assembled context
        block.  Chunks are appended in order until this limit is exceeded,
        preventing the prompt from growing too large for the model context
        window.

    Returns
    -------
    str
        The fully assembled system prompt ready to pass to
        ``generator.generate_stream`` or ``generator.generate``.
    """
    if not chunks:
        return _NO_CONTEXT_TEMPLATE

    # Respect the max_context_chars budget: include chunks in order until
    # the budget is exhausted.
    trimmed_chunks: list[dict[str, Any]] = []
    char_count = 0

    for chunk in chunks:
        content = chunk.get("content", "")
        # Rough estimate of the formatted block size (content + header).
        block_size = len(content) + 100  # ~100 chars for the header + separator
        if char_count + block_size > max_context_chars and trimmed_chunks:
            break
        trimmed_chunks.append(chunk)
        char_count += block_size

    context_text = format_context_chunks(trimmed_chunks)
    return _SYSTEM_PROMPT_TEMPLATE.format(context=context_text)
