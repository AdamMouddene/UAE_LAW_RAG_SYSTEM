"""Question -> most relevant chunks.

Usage: python -m src.search "How long is the probation period?"
"""
import sys

from qdrant_client import QdrantClient

from src.index import COLLECTION, open_db


def dense(client: QdrantClient, q: dict, k: int = 20) -> list[dict]:
    """Rank chunks by cosine similarity with the question."""
    res = client.query_points(COLLECTION, query=q["dense"], using="dense", limit=k)
    return [{**p.payload, "score": p.score} for p in res.points]


def unique_articles(chunks: list[dict]) -> list[dict]:
    """Keep the best chunk of each article; Arabic and English share a key."""
    best: dict[str, dict] = {}
    for c in chunks:
        best.setdefault(c["key"], c)
    return list(best.values())


if __name__ == "__main__":
    from src.embed import embed

    sys.stdout.reconfigure(encoding="utf-8")
    client = open_db()
    for question in sys.argv[1:]:
        print(f"\n{question}")
        for rank, c in enumerate(unique_articles(dense(client, embed([question])[0]))[:5], 1):
            print(f"  {rank}. {c['score']:.3f}  article {c['article']:<3} [{c['lang']}] {c['title']}")
    client.close()
