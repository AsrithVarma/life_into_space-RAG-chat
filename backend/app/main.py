"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.database import engine
from app.routers import chat, documents, health

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Lifespan: verify DB connection on startup, dispose engine on shutdown
# ------------------------------------------------------------------

@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan handler.

    On startup  -- verify that the database is reachable.
    On shutdown -- dispose of the connection pool gracefully.
    """
    # --- Startup ---
    logger.info("Starting RAG Chat API ...")
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("Database connection verified.")
    except Exception:
        logger.exception(
            "Could not connect to the database. "
            "The application will start, but requests requiring the DB will fail."
        )

    yield

    # --- Shutdown ---
    logger.info("Shutting down RAG Chat API ...")
    await engine.dispose()
    logger.info("Database engine disposed.")


# ------------------------------------------------------------------
# Application factory
# ------------------------------------------------------------------

app = FastAPI(
    title="RAG Chat API",
    description="Retrieval-Augmented Generation chat backend",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS -- allow all origins for local development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers.
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
