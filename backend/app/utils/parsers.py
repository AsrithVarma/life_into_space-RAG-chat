"""File parsers for extracting text from various document formats.

Supported formats: PDF, DOCX, TXT, MD, HTML, CSV.
Each parser returns a dict with 'text' and 'metadata' keys.
"""

from __future__ import annotations

import csv
import io
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def _sanitize_text(text: str) -> str:
    """Remove null bytes and other problematic characters for PostgreSQL."""
    return text.replace("\x00", "")


def _word_count(text: str) -> int:
    """Return the number of whitespace-delimited words in *text*."""
    return len(text.split())


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def parse_pdf(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Extract text from a PDF using PyMuPDF (fitz).

    Returns per-page text joined with double newlines, plus metadata
    including page_count and word_count.
    """
    import fitz  # PyMuPDF

    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages: list[dict[str, Any]] = []
    full_text_parts: list[str] = []

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text") or ""
        text = _sanitize_text(text.strip())
        if text:
            pages.append({"page_number": page_num + 1, "text": text})
            full_text_parts.append(text)

    full_text = "\n\n".join(full_text_parts)
    page_count = len(pages)
    doc.close()

    return {
        "text": full_text,
        "metadata": {
            "filename": filename,
            "file_type": "pdf",
            "page_count": page_count,
            "word_count": _word_count(full_text),
            "pages": pages,
        },
    }


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------

def parse_docx(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Extract text from a DOCX file using python-docx.

    Returns all paragraph text joined with newlines.
    """
    from docx import Document as DocxDocument

    doc = DocxDocument(io.BytesIO(file_bytes))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    full_text = "\n".join(paragraphs)

    return {
        "text": full_text,
        "metadata": {
            "filename": filename,
            "file_type": "docx",
            "paragraph_count": len(paragraphs),
            "word_count": _word_count(full_text),
        },
    }


# ---------------------------------------------------------------------------
# TXT / Markdown
# ---------------------------------------------------------------------------

def parse_text(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Extract text from a plain-text or Markdown file.

    Tries UTF-8 first, then falls back to latin-1.
    """
    try:
        text = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = file_bytes.decode("latin-1")

    text = text.strip()
    ext = Path(filename).suffix.lower().lstrip(".")
    file_type = ext if ext in ("txt", "md") else "txt"

    return {
        "text": text,
        "metadata": {
            "filename": filename,
            "file_type": file_type,
            "line_count": text.count("\n") + 1 if text else 0,
            "word_count": _word_count(text),
        },
    }


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def parse_html(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Extract clean text from an HTML file using BeautifulSoup.

    Strips all tags, scripts, and styles.
    """
    from bs4 import BeautifulSoup

    try:
        html_str = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        html_str = file_bytes.decode("latin-1")

    soup = BeautifulSoup(html_str, "html.parser")

    # Remove script and style elements.
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)

    return {
        "text": text,
        "metadata": {
            "filename": filename,
            "file_type": "html",
            "word_count": _word_count(text),
        },
    }


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------

def parse_csv(file_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Convert CSV rows into readable text.

    If a header row is present, each row is formatted as
    ``header1: value1, header2: value2, ...``.  Otherwise rows are
    joined with commas.
    """
    try:
        text_content = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text_content = file_bytes.decode("latin-1")

    reader = csv.reader(io.StringIO(text_content))
    rows = list(reader)

    if not rows:
        return {
            "text": "",
            "metadata": {
                "filename": filename,
                "file_type": "csv",
                "row_count": 0,
                "word_count": 0,
            },
        }

    # Treat first row as headers.
    headers = rows[0]
    text_lines: list[str] = []

    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        parts = [
            f"{headers[i]}: {row[i]}" if i < len(headers) else row[i]
            for i in range(len(row))
        ]
        text_lines.append(", ".join(parts))

    full_text = "\n".join(text_lines)

    return {
        "text": full_text,
        "metadata": {
            "filename": filename,
            "file_type": "csv",
            "row_count": len(rows) - 1,
            "column_count": len(headers),
            "headers": headers,
            "word_count": _word_count(full_text),
        },
    }


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

# Map lowercase extensions to parser functions.
PARSERS: dict[str, Any] = {
    "pdf": parse_pdf,
    "docx": parse_docx,
    "txt": parse_text,
    "md": parse_text,
    "html": parse_html,
    "htm": parse_html,
    "csv": parse_csv,
}

SUPPORTED_EXTENSIONS: set[str] = set(PARSERS.keys())


def parse_file(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Detect file type by extension and delegate to the appropriate parser.

    Raises ``ValueError`` if the extension is not supported.
    """
    ext = Path(filename).suffix.lower().lstrip(".")

    parser = PARSERS.get(ext)
    if parser is None:
        raise ValueError(
            f"Unsupported file type: '.{ext}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    logger.info("Parsing file %r with %s parser", filename, ext)
    return parser(file_bytes, filename=filename)
