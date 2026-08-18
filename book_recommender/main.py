from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .dependencies import get_book_service, get_settings
from .models import HealthResponse, RecommendationResponse, SearchResponse
from .repository import CatalogNotReady
from .service import BookService

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="Semantic Book Recommender",
    description="Semantic search and book-to-book recommendations for your own catalog.",
    version="0.1.0",
)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")


def require_service() -> BookService:
    try:
        return get_book_service()
    except CatalogNotReady as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


ServiceDependency = Annotated[BookService, Depends(require_service)]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    try:
        service = get_book_service()
        return HealthResponse(status="ok", ready=True, table_count=service.count())
    except CatalogNotReady as exc:
        return HealthResponse(status="setup_required", ready=False, detail=str(exc))


@app.get("/api/config")
def config() -> dict[str, str | int]:
    return {
        "embedding_model": settings.embedding_model,
        "embedding_dimensions": settings.embedding_dimensions,
    }


@app.get("/api/books/random")
def random_books(
    service: ServiceDependency,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> dict:
    return {"results": service.random_books(limit)}


@app.get("/api/books/{custom_id}")
def get_book(
    custom_id: str,
    service: ServiceDependency,
):
    book = service.get_book(custom_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.get(
    "/api/books/{custom_id}/recommendations",
    response_model=RecommendationResponse,
)
def recommendations(
    custom_id: str,
    service: ServiceDependency,
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> RecommendationResponse:
    try:
        seed, results = service.recommend(custom_id, limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RecommendationResponse(seed=seed, results=results)


@app.get("/api/search", response_model=SearchResponse)
def search(
    service: ServiceDependency,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    limit: Annotated[int, Query(ge=1, le=48)] = 12,
) -> SearchResponse:
    return SearchResponse(query=q, results=service.search(q, limit))
