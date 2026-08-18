from __future__ import annotations

import random
from pathlib import Path

import lancedb
import pandas as pd


class CatalogNotReady(RuntimeError):
    """Raised when no imported LanceDB catalog is available."""


class BookRepository:
    def __init__(
        self,
        db_uri: Path,
        table_name: str,
        *,
        nprobes: int = 20,
        refine_factor: int = 10,
    ):
        if not db_uri.exists():
            raise CatalogNotReady(
                f"Catalog database not found at {db_uri}. Run bookrec-ingest first."
            )

        self.db = lancedb.connect(str(db_uri))
        if table_name not in self.db.list_tables().tables:
            raise CatalogNotReady(
                f"Table {table_name!r} does not exist in {db_uri}. Run bookrec-ingest first."
            )

        self.table = self.db.open_table(table_name)
        self.nprobes = nprobes
        self.refine_factor = refine_factor

    def count(self) -> int:
        return len(self.table)

    def find_by_id(self, custom_id: str) -> dict | None:
        escaped_id = custom_id.replace("'", "''")
        frame = (
            self.table.search()
            .where(f"custom_id = '{escaped_id}'")
            .limit(1)
            .to_pandas()
        )
        if frame.empty:
            return None
        return frame.iloc[0].to_dict()

    def vector_search(self, vector: list[float], limit: int) -> pd.DataFrame:
        query = (
            self.table.search(vector, vector_column_name="embedding")
            .distance_type("cosine")
            .nprobes(self.nprobes)
            .refine_factor(self.refine_factor)
            .limit(limit)
        )
        return query.to_pandas()

    def sample(self, limit: int) -> pd.DataFrame:
        # LanceDB does not currently expose a portable random-row query. Pull a
        # bounded pool so this endpoint does not materialize the whole catalog.
        total = self.count()
        pool_size = min(total, max(limit * 20, 100))
        start = random.randint(0, max(0, total - pool_size))
        frame = self.table.search().offset(start).limit(pool_size).to_pandas()
        if len(frame) <= limit:
            return frame
        indices = random.sample(range(len(frame)), limit)
        return frame.iloc[indices].reset_index(drop=True)
