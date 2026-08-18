import pandas as pd

from book_recommender.service import BookService, deduplicate_rows, normalize_isbn


class FakeRepository:
    def __init__(self):
        self.rows = [
            {
                "custom_id": "1",
                "isbn": "978-1",
                "title": "種子書",
                "author": "作者甲",
                "embedding": [1.0, 0.0],
            },
            {
                "custom_id": "2",
                "isbn": "978-2",
                "title": "推薦書",
                "author": "作者乙",
                "embedding": [0.9, 0.1],
                "_distance": 0.01,
            },
        ]

    def count(self):
        return len(self.rows)

    def find_by_id(self, custom_id):
        return next((row for row in self.rows if row["custom_id"] == custom_id), None)

    def vector_search(self, vector, limit):
        return pd.DataFrame(self.rows[:limit])

    def sample(self, limit):
        return pd.DataFrame(self.rows[:limit])


class FakeEmbedder:
    def embed_one(self, text):
        return [1.0, 0.0]


def test_normalize_isbn():
    assert normalize_isbn("978-1-234") == "9781234"


def test_deduplicates_by_normalized_title():
    rows = [
        {"custom_id": "1", "title": "相同：書名", "author": "甲"},
        {"custom_id": "2", "title": "相同書名", "author": "乙"},
    ]

    assert len(deduplicate_rows(rows, 10)) == 1


def test_book_to_book_recommendation_excludes_seed():
    service = BookService(FakeRepository(), FakeEmbedder(), candidate_multiplier=5)

    seed, recommendations = service.recommend("1", 5)

    assert seed.title == "種子書"
    assert [book.title for book in recommendations] == ["推薦書"]


def test_semantic_search_uses_embedder():
    service = BookService(FakeRepository(), FakeEmbedder())

    results = service.search("測試查詢", 1)

    assert results[0].title == "種子書"

