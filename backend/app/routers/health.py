"""Health-check endpoint."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db_session

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get(
    "/api/health",
    summary="Application health check",
)
async def health_check(
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Return service health status.

    Performs a lightweight ``SELECT 1`` to confirm that the database
    connection is alive.
    """
    db_status = "connected"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"
        logger.exception("Database health check failed")

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "database": db_status,
    }
