from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Iterator
from pathlib import Path

import lancedb
import pandas as pd
import pyarrow as pa

from .embeddings import OpenAIEmbedder
from .settings import Settings

CATALOG_FIELDS = (
    "id",
    "isbn",
    "title",
    "author",
    "year",
    "description",
    "subjects",
    "location",
    "call_number",
    "text",
)
STORED_FIELDS = (
    "custom_id",
    "isbn",
    "title",
    "author",
    "year",
    "description",
    "subjects",
    "location",
    "call_number",
    "text",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Embed a CSV, JSONL, or Parquet catalog and import it into LanceDB."
    )
    parser.add_argument("--input", required=True, type=Path, help="Catalog file to import.")
    parser.add_argument(
        "--column-map",
        type=Path,
        help="Optional JSON object mapping source column names to canonical names.",
    )
    parser.add_argument("--db-uri", type=Path, help="Overrides BOOKREC_DB_URI.")
    parser.add_argument("--table", help="Overrides BOOKREC_TABLE_NAME.")
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--chunk-size", type=int, default=5000)
    parser.add_argument(
        "--mode",
        choices=("create", "overwrite", "append"),
        default="create",
        help="Use overwrite explicitly when replacing an existing table.",
    )
    parser.add_argument(
        "--index",
        choices=("auto", "yes", "no"),
        default="auto",
        help="Auto builds IVF-PQ only for catalogs with at least 1000 rows.",
    )
    return parser.parse_args()


def load_column_map(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    mapping = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(mapping, dict) or not all(
        isinstance(source, str) and isinstance(target, str)
        for source, target in mapping.items()
    ):
        raise ValueError("Column map must be a JSON object of source-to-target strings.")
    invalid = sorted(set(mapping.values()) - set(CATALOG_FIELDS))
    if invalid:
        raise ValueError(f"Unsupported canonical fields in column map: {', '.join(invalid)}")
    return mapping


def iter_frames(path: Path, chunk_size: int) -> Iterator[pd.DataFrame]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        yield from pd.read_csv(
            path,
            dtype=str,
            keep_default_na=False,
            chunksize=chunk_size,
            encoding="utf-8-sig",
        )
        return
    if suffix in {".jsonl", ".ndjson"}:
        yield pd.read_json(path, lines=True, dtype=False).fillna("")
        return
    if suffix == ".parquet":
        yield pd.read_parquet(path).fillna("")
        return
    raise ValueError("Input must be .csv, .jsonl, .ndjson, or .parquet")


def canonicalize_columns(frame: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    result = frame.rename(columns=mapping).copy()
    if "title" not in result.columns:
        raise ValueError("Input catalog needs a title column after applying --column-map.")
    for field in CATALOG_FIELDS:
        if field not in result.columns:
            result[field] = ""
    return result[list(CATALOG_FIELDS)].fillna("").astype(str)


def _stable_id(row: pd.Series, ordinal: int) -> str:
    supplied = row["id"].strip()
    if supplied:
        return supplied
    source = "\x1f".join(
        row[field].strip()
        for field in ("isbn", "title", "author", "year", "location", "call_number")
    )
    digest = hashlib.sha256(f"{source}\x1f{ordinal}".encode()).hexdigest()[:24]
    return f"book-{digest}"


def _embedding_text(row: pd.Series) -> str:
    supplied = row["text"].strip()
    if supplied:
        return supplied
    parts = [
        f"書名: {row['title'].strip()}",
        f"作者: {row['author'].strip()}" if row["author"].strip() else "",
        f"內容簡介: {row['description'].strip()}" if row["description"].strip() else "",
        f"主題: {row['subjects'].strip()}" if row["subjects"].strip() else "",
    ]
    return "；".join(part for part in parts if part)


def prepare_records(frame: pd.DataFrame, start_ordinal: int) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    for offset, (_, row) in enumerate(frame.iterrows()):
        if not row["title"].strip():
            continue
        record = {
            "custom_id": _stable_id(row, start_ordinal + offset),
            "isbn": row["isbn"].strip(),
            "title": row["title"].strip(),
            "author": row["author"].strip(),
            "year": row["year"].strip(),
            "description": row["description"].strip(),
            "subjects": row["subjects"].strip(),
            "location": row["location"].strip(),
            "call_number": row["call_number"].strip(),
            "text": _embedding_text(row),
        }
        records.append(record)
    return records


def schema(dimensions: int) -> pa.Schema:
    return pa.schema(
        [*(pa.field(field, pa.string()) for field in STORED_FIELDS),
         pa.field("embedding", pa.list_(pa.float32(), dimensions))]
    )


def import_catalog(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    input_path = args.input.expanduser().resolve()
    if not input_path.is_file():
        raise FileNotFoundError(f"Catalog not found: {input_path}")
    if args.batch_size < 1 or args.chunk_size < 1:
        raise ValueError("Batch and chunk sizes must be positive integers.")

    db_uri = (args.db_uri or settings.db_uri).expanduser()
    table_name = args.table or settings.table_name
    column_map = load_column_map(args.column_map)
    embedder = OpenAIEmbedder(settings.embedding_model, settings.embedding_dimensions)
    db = lancedb.connect(str(db_uri))
    table = None
    imported = 0
    ordinal = 0

    existing_tables = db.list_tables().tables
    if args.mode == "create" and table_name in existing_tables:
        raise RuntimeError(
            f"Table {table_name!r} already exists. Use --mode append or --mode overwrite."
        )
    if args.mode == "append" and table_name in existing_tables:
        table = db.open_table(table_name)

    for raw_frame in iter_frames(input_path, args.chunk_size):
        canonical = canonicalize_columns(raw_frame, column_map)
        records = prepare_records(canonical, ordinal)
        ordinal += len(raw_frame)
        for batch_start in range(0, len(records), args.batch_size):
            batch = records[batch_start : batch_start + args.batch_size]
            embeddings = embedder.embed([record["text"] for record in batch])
            for record, embedding in zip(batch, embeddings, strict=True):
                record["embedding"] = embedding
            arrow_table = pa.Table.from_pylist(batch, schema=settings_schema(settings))
            if table is None:
                create_mode = "overwrite" if args.mode == "overwrite" else "create"
                table = db.create_table(table_name, arrow_table, mode=create_mode)
            else:
                table.add(arrow_table)
            imported += len(batch)
            print(f"Imported {imported} books", flush=True)

    if table is None:
        raise ValueError("No rows with a non-empty title were found.")

    should_index = args.index == "yes" or (args.index == "auto" and len(table) >= 1000)
    if should_index:
        partitions = min(256, max(1, int(math.sqrt(len(table)))))
        table.create_index(
            vector_column_name="embedding",
            metric="cosine",
            index_type="IVF_PQ",
            num_partitions=partitions,
            num_sub_vectors=64,
            replace=True,
        )
        print(f"Created IVF-PQ cosine index with {partitions} partitions.")
    else:
        print("Skipped IVF-PQ index; LanceDB will use flat vector search.")

    print(f"Catalog ready: {len(table)} rows in {db_uri} / {table_name}")
    return imported


def settings_schema(settings: Settings) -> pa.Schema:
    return schema(settings.embedding_dimensions)


def main() -> None:
    import_catalog(parse_args())


if __name__ == "__main__":
    main()
