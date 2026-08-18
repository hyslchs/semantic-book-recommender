from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    db_uri: Path
    table_name: str
    embedding_model: str
    embedding_dimensions: int
    candidate_multiplier: int
    nprobes: int
    refine_factor: int
    cors_origins: tuple[str, ...]

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        raw_origins = os.getenv("BOOKREC_CORS_ORIGINS", "http://localhost:8000")
        return cls(
            db_uri=Path(os.getenv("BOOKREC_DB_URI", "storage/lancedb")).expanduser(),
            table_name=os.getenv("BOOKREC_TABLE_NAME", "books"),
            embedding_model=os.getenv(
                "BOOKREC_EMBEDDING_MODEL", "text-embedding-3-large"
            ),
            embedding_dimensions=int(os.getenv("BOOKREC_EMBEDDING_DIMENSIONS", "768")),
            candidate_multiplier=max(
                1, int(os.getenv("BOOKREC_CANDIDATE_MULTIPLIER", "25"))
            ),
            nprobes=max(1, int(os.getenv("BOOKREC_NPROBES", "20"))),
            refine_factor=max(1, int(os.getenv("BOOKREC_REFINE_FACTOR", "10"))),
            cors_origins=tuple(
                origin.strip() for origin in raw_origins.split(",") if origin.strip()
            ),
        )
