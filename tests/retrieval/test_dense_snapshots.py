"""Removed and partially uploaded corpus contents must not leak into retrieval."""
import pytest
from app.retrieval.dense import DenseRetriever
from app.ingestion.chunker import LegalChunk


def chunk(index, text):
    return LegalChunk(chunk_id=str(index), doc_id=str(index), language="en" if index % 2 else "de",
                      article_id="Article 9", title="Fixture", chapter="Test", text=text,
                      context_header="", full_content=text, token_count=len(text.split()), char_length=len(text))


@pytest.fixture
def dense():
    retriever = DenseRetriever(storage_path=None)
    yield retriever
    retriever.client.close()


def test_shrinking_and_empty_corpora_exclude_old_points(dense):
    old = [chunk(1, "risk old-private-marker"), chunk(2, "risk old-second-marker"), chunk(3, "risk third-marker")]
    dense.index(old)
    assert len(dense.search("risk", 10)) == 3
    dense.index([chunk(4, "risk current-public-marker")])
    assert [c.chunk_id for c, _ in dense.search("risk", 10)] == ["4"]
    dense.index([])
    assert dense.search("risk", 10) == []


def test_failed_upload_keeps_last_successful_snapshot(dense, monkeypatch):
    dense.index([chunk(1, "risk original")])
    def unavailable(**kwargs):
        raise RuntimeError("injected upload failure")
    monkeypatch.setattr(dense.client, "upsert", unavailable)
    with pytest.raises(RuntimeError):
        dense.index([chunk(2, "risk replacement")])
    assert [c.chunk_id for c, _ in dense.search("risk", 10)] == ["1"]


def test_search_requires_index_and_duplicate_ids_are_rejected(dense):
    with pytest.raises(RuntimeError, match="not been built"):
        dense.search("risk")
    with pytest.raises(ValueError, match="unique"):
        dense.index([chunk(1, "first"), chunk(1, "second")])


def test_reindexing_same_snapshot_is_idempotent_and_preserves_language(dense):
    corpus = [chunk(1, "risk english"), chunk(2, "risk german")]
    dense.index(corpus)
    before = dense.client.count(dense.collection_name).count
    dense.index(list(reversed(corpus)))
    assert dense.client.count(dense.collection_name).count == before
    assert [c.chunk_id for c, _ in dense.search("risk", 10, language="de")] == ["2"]
