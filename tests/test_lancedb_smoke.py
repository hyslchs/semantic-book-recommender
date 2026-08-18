from argparse import Namespace

import lancedb
import pyarrow as pa

from book_recommender.ingest import import_catalog
from book_recommender.repository import BookRepository


def test_repository_queries_real_lancedb(tmp_path):
    db_uri = tmp_path / "catalog"
    schema = pa.schema(
        [
            pa.field("custom_id", pa.string()),
            pa.field("isbn", pa.string()),
            pa.field("title", pa.string()),
            pa.field("author", pa.string()),
            pa.field("year", pa.string()),
            pa.field("description", pa.string()),
            pa.field("subjects", pa.string()),
            pa.field("location", pa.string()),
            pa.field("call_number", pa.string()),
            pa.field("text", pa.string()),
            pa.field("embedding", pa.list_(pa.float32(), 4)),
        ]
    )
    rows = [
        {
            "custom_id": "book-1",
            "isbn": "",
            "title": "第一本書",
            "author": "作者",
            "year": "2026",
            "description": "",
            "subjects": "測試",
            "location": "",
            "call_number": "",
            "text": "第一本書",
            "embedding": [1.0, 0.0, 0.0, 0.0],
        },
        {
            "custom_id": "book-2",
            "isbn": "",
            "title": "第二本書",
            "author": "作者",
            "year": "2025",
            "description": "",
            "subjects": "測試",
            "location": "",
            "call_number": "",
            "text": "第二本書",
            "embedding": [0.9, 0.1, 0.0, 0.0],
        },
    ]
    db = lancedb.connect(db_uri)
    db.create_table("books", pa.Table.from_pylist(rows, schema=schema))

    repository = BookRepository(db_uri, "books")

    assert repository.count() == 2
    assert repository.find_by_id("book-1")["title"] == "第一本書"
    assert repository.vector_search([1.0, 0.0, 0.0, 0.0], 2).iloc[0]["custom_id"] == "book-1"
    assert len(repository.sample(1)) == 1


def test_import_catalog_end_to_end_without_external_api(tmp_path, monkeypatch):
    catalog = tmp_path / "books.csv"
    catalog.write_text(
        "id,title,author,description\n"
        "a-1,虛構書甲,作者甲,第一筆測試資料\n"
        "a-2,虛構書乙,作者乙,第二筆測試資料\n",
        encoding="utf-8",
    )
    db_uri = tmp_path / "imported-db"

    class FakeEmbedder:
        def __init__(self, model, dimensions):
            self.dimensions = dimensions

        def embed(self, texts):
            return [[1.0] + [0.0] * (self.dimensions - 1) for _ in texts]

    monkeypatch.setattr("book_recommender.ingest.OpenAIEmbedder", FakeEmbedder)
    args = Namespace(
        input=catalog,
        column_map=None,
        db_uri=db_uri,
        table="books",
        batch_size=1,
        chunk_size=10,
        mode="create",
        index="no",
    )

    assert import_catalog(args) == 2
    repository = BookRepository(db_uri, "books")
    assert repository.count() == 2
    assert repository.find_by_id("a-2")["title"] == "虛構書乙"
