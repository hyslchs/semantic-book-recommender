from __future__ import annotations

from functools import lru_cache

from .embeddings import OpenAIEmbedder
from .repository import BookRepository
from .service import BookService
from .settings import Settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache(maxsize=1)
def get_book_service() -> BookService:
    settings = get_settings()
    repository = BookRepository(
        settings.db_uri,
        settings.table_name,
        nprobes=settings.nprobes,
        refine_factor=settings.refine_factor,
    )
    embedder = OpenAIEmbedder(
        settings.embedding_model,
        settings.embedding_dimensions,
    )
    return BookService(repository, embedder, settings.candidate_multiplier)

