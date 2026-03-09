"""Application configuration using Pydantic BaseSettings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """RAG Chat application settings.

    Values are read from environment variables or a .env file located
    in the backend/ directory.
    """

    DATABASE_URL: str = "postgresql+asyncpg://postgres:yourpassword@localhost:5432/ragdb"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    LLM_MODEL: str = "llama3.2:latest"
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 5

    # Generation parameters for Ollama
    LLM_TEMPERATURE: float = 0.1
    LLM_NUM_CTX: int = 8192

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Singleton instance used throughout the application.
settings = Settings()
