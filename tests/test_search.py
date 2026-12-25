import pytest
from qdrant_client import QdrantClient

from src.index import DIMENSIONS, build
from src.search import dense, unique_articles


def vector(*start):
    return {"dense": [*start, *[0.0] * (DIMENSIONS - len(start))], "idx": [1], "val": [1.0]}


def chunk(key, lang="en"):
    return {"chunk_id": f"{key}:{lang}:0", "key": key, "lang": lang}


@pytest.fixture
def client():
    c = QdrantClient(":memory:")
    build(c, [chunk("7:1"), chunk("7:2")], [vector(1.0, 0.0), vector(0.6, 0.8)])
    return c


def test_ranks_by_cosine_similarity(client):
    found = dense(client, vector(0.8, 0.6))
    assert [c["key"] for c in found] == ["7:2", "7:1"]
    assert found[0]["score"] == pytest.approx(0.96)  # 0.6*0.8 + 0.8*0.6


def test_rebuilding_removes_old_chunks(client):
    build(client, [chunk("7:3")], [vector(1.0)])
    assert [c["key"] for c in dense(client, vector(1.0))] == ["7:3"]


def test_arabic_and_english_count_as_one_article():
    chunks = [chunk("7:1", "ar"), chunk("7:2"), chunk("7:1", "en")]
    assert [(c["key"], c["lang"]) for c in unique_articles(chunks)] == [("7:1", "ar"), ("7:2", "en")]
