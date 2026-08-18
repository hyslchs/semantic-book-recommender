import pandas as pd
import pytest

from book_recommender.ingest import canonicalize_columns, prepare_records


def test_column_mapping_and_record_preparation():
    source = pd.DataFrame(
        [{"書名": "山與海", "作者": "測試作者", "內容": "自然書寫"}]
    )
    canonical = canonicalize_columns(
        source,
        {"書名": "title", "作者": "author", "內容": "description"},
    )
    records = prepare_records(canonical, 0)

    assert len(records) == 1
    assert records[0]["custom_id"].startswith("book-")
    assert records[0]["title"] == "山與海"
    assert "內容簡介: 自然書寫" in records[0]["text"]


def test_supplied_id_and_text_are_preserved():
    source = pd.DataFrame(
        [{"id": "catalog-1", "title": "一本書", "text": "自訂向量文本"}]
    )
    records = prepare_records(canonicalize_columns(source, {}), 0)

    assert records[0]["custom_id"] == "catalog-1"
    assert records[0]["text"] == "自訂向量文本"


def test_blank_titles_are_skipped():
    source = pd.DataFrame([{"title": ""}, {"title": "有效書名"}])
    records = prepare_records(canonicalize_columns(source, {}), 0)

    assert [record["title"] for record in records] == ["有效書名"]


def test_title_is_required():
    with pytest.raises(ValueError, match="title"):
        canonicalize_columns(pd.DataFrame([{"author": "作者"}]), {})

