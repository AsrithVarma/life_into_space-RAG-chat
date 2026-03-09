"""ORM models package.

Exposes the declarative Base and all model classes so that Alembic and
the rest of the application can import them from a single location.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""

    pass


# Import models AFTER Base is defined so they can reference it.
from app.models.chunk import DocumentChunk  # noqa: E402
from app.models.conversation import Conversation, ConversationMessage  # noqa: E402
from app.models.document import Document  # noqa: E402

__all__ = [
    "Base",
    "Document",
    "DocumentChunk",
    "Conversation",
    "ConversationMessage",
]
