"""Document chunking service using LangChain's RecursiveCharacterTextSplitter.

Splits raw document text into overlapping chunks suitable for embedding and
retrieval.  Chunk size / overlap are pulled from ``app.config.settings``.

An *adaptive* mode automatically adjusts strategy based on document length:
- Short documents (< 500 chars) are returned as-is (no splitting).
- Very long documents (> 50 000 chars) use larger 768-token chunks.
- Everything else uses the default settings.
"""

from __future__ import annotations

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import settings

# -----------------------------------------------------------------------
# Token counting helper (cl100k_base covers GPT-family *and* is a good
# general-purpose tokeniser for approximating sub-word counts).
# -----------------------------------------------------------------------
_ENCODING = tiktoken.get_encoding("cl100k_base")


def _count_tokens(text: str) -> int:
    """Return the token count for *text* using the cl100k_base encoding."""
    return len(_ENCODING.encode(text))


# -----------------------------------------------------------------------
# Separator hierarchy used by the recursive splitter.
# -----------------------------------------------------------------------
_SEPARATORS: list[str] = [
    "\n\n",   # paragraph breaks
    "\n",     # line breaks
    ". ",     # sentence breaks (period + space)
    "? ",     # sentence breaks (question mark)
    "! ",     # sentence breaks (exclamation mark)
    " ",      # word boundaries
    "",       # character-level fallback
]


# -----------------------------------------------------------------------
# Splitter factory
# -----------------------------------------------------------------------

def _make_splitter(
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> RecursiveCharacterTextSplitter:
    """Build a ``RecursiveCharacterTextSplitter`` with the given parameters.

    Falls back to values from ``settings`` when arguments are *None*.
    """
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size or settings.CHUNK_SIZE,
        chunk_overlap=chunk_overlap or settings.CHUNK_OVERLAP,
        separators=_SEPARATORS,
        length_function=len,          # character-based length
        is_separator_regex=False,
    )


# -----------------------------------------------------------------------
# Public API
# -----------------------------------------------------------------------

def chunk_text(text: str) -> list[dict]:
    """Split *text* into overlapping chunks using the default settings.

    Returns
    -------
    list[dict]
        Each dict contains:
        - ``content``     : the chunk text
        - ``chunk_index`` : zero-based position
        - ``token_count`` : approximate token count (cl100k_base)
    """
    splitter = _make_splitter()
    parts = splitter.split_text(text)
    return [
        {
            "content": part,
            "chunk_index": idx,
            "token_count": _count_tokens(part),
        }
        for idx, part in enumerate(parts)
    ]


def chunk_text_adaptive(text: str) -> list[dict]:
    """Split *text* with strategy chosen by document length.

    Strategy
    --------
    - **Short** (< 500 chars):  no splitting; return the full text as one chunk.
    - **Long** (> 50 000 chars): use larger chunks (768 chars) to keep the
      total number of chunks manageable while still capturing context.
    - **Default**: use ``settings.CHUNK_SIZE`` / ``settings.CHUNK_OVERLAP``.

    Returns
    -------
    list[dict]
        Same schema as :func:`chunk_text`.
    """
    doc_len = len(text)

    # --- Short document: no splitting needed --------------------------
    if doc_len < 500:
        return [
            {
                "content": text,
                "chunk_index": 0,
                "token_count": _count_tokens(text),
            }
        ]

    # --- Very long document: larger chunks ----------------------------
    if doc_len > 50_000:
        splitter = _make_splitter(chunk_size=768, chunk_overlap=settings.CHUNK_OVERLAP)
        parts = splitter.split_text(text)
        return [
            {
                "content": part,
                "chunk_index": idx,
                "token_count": _count_tokens(part),
            }
            for idx, part in enumerate(parts)
        ]

    # --- Default strategy ---------------------------------------------
    return chunk_text(text)
