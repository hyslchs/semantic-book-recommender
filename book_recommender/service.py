from __future__ import annotations

import re
from collections.abc import Iterable

import pandas as pd

from .embeddings import OpenAIEmbedder
from .models import Book
from .repository import BookRepository


def normalize_isbn(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"[^0-9X]", "", str(value).strip().upper())


def normalize_title(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = re.sub(r"[\[(].*?[])]", "", str(value).strip())
    return re.sub(r"[^\w\u4e00-\u9fff]", "", text).lower()


def _string(value: object) -> str:
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return ""
    return str(value)


def row_to_book(row: dict) -> Book:
    distance = row.get("_distance")
    return Book(
        custom_id=_string(row.get("custom_id")),
        isbn=_string(row.get("isbn")),
        title=_string(row.get("title")),
        author=_string(row.get("author")),
        year=_string(row.get("year")),
        description=_string(row.get("description")),
        subjects=_string(row.get("subjects")),
        location=_string(row.get("location")),
        call_number=_string(row.get("call_number")),
        distance=float(distance) if distance is not None and not pd.isna(distance) else None,
    )


def deduplicate_rows(
    rows: Iterable[dict],
    limit: int,
    *,
    exclude: dict | None = None,
) -> list[Book]:
    excluded_id = _string(exclude.get("custom_id")) if exclude else ""
    excluded_isbn = normalize_isbn(exclude.get("isbn")) if exclude else ""
    excluded_title = normalize_title(exclude.get("title")) if exclude else ""
    seen_ids: set[str] = set()
    seen_isbns: set[str] = set()
    seen_titles: set[str] = set()
    books: list[Book] = []

    for row in rows:
        custom_id = _string(row.get("custom_id"))
        isbn = normalize_isbn(row.get("isbn"))
        title = normalize_title(row.get("title"))

        if custom_id and custom_id == excluded_id:
            continue
        if excluded_isbn and isbn == excluded_isbn:
            continue
        if excluded_title and title == excluded_title:
            continue
        if custom_id and custom_id in seen_ids:
            continue
        if isbn and isbn in seen_isbns:
            continue
        if title and title in seen_titles:
            continue

        books.append(row_to_book(row))
        if custom_id:
            seen_ids.add(custom_id)
        if isbn:
            seen_isbns.add(isbn)
        if title:
            seen_titles.add(title)
        if len(books) >= limit:
            break

    return books


class BookService:
    def __init__(
        self,
        repository: BookRepository,
        embedder: OpenAIEmbedder,
        candidate_multiplier: int = 25,
    ):
        self.repository = repository
        self.embedder = embedder
        self.candidate_multiplier = max(1, candidate_multiplier)

    def count(self) -> int:
        return self.repository.count()

    def random_books(self, limit: int) -> list[Book]:
        return deduplicate_rows(self.repository.sample(limit * 4).to_dict("records"), limit)

    def get_book(self, custom_id: str) -> Book | None:
        row = self.repository.find_by_id(custom_id)
        return row_to_book(row) if row else None

    def search(self, query: str, limit: int) -> list[Book]:
        vector = self.embedder.embed_one(query)
        rows = self.repository.vector_search(
            vector, limit * self.candidate_multiplier
        ).to_dict("records")
        return deduplicate_rows(rows, limit)

    def recommend(self, custom_id: str, limit: int) -> tuple[Book, list[Book]]:
        seed_row = self.repository.find_by_id(custom_id)
        if not seed_row:
            raise ValueError("Book not found")
        vector = list(seed_row["embedding"])
        rows = self.repository.vector_search(
            vector, limit * self.candidate_multiplier
        ).to_dict("records")
        return row_to_book(seed_row), deduplicate_rows(rows, limit, exclude=seed_row)

