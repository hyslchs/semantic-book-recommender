from __future__ import annotations

from pydantic import BaseModel


class Book(BaseModel):
    custom_id: str
    isbn: str = ""
    title: str
    author: str = ""
    year: str = ""
    description: str = ""
    subjects: str = ""
    location: str = ""
    call_number: str = ""
    distance: float | None = None


class HealthResponse(BaseModel):
    status: str
    ready: bool
    table_count: int = 0
    detail: str | None = None


class SearchResponse(BaseModel):
    query: str
    results: list[Book]


class RecommendationResponse(BaseModel):
    seed: Book
    results: list[Book]

