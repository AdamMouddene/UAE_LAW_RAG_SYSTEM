"""chunks.jsonl -> Qdrant index in qdrant_db/ (a local folder, no server).

Usage: python -m src.index
"""
import json
import uuid
from pathlib import Path

from qdrant_client import QdrantClient, models as m

CHUNKS = Path("data/processed/chunks.jsonl")
DB = "qdrant_db"
COLLECTION = "uae_law"
DIMENSIONS = 1024


def open_db() -> QdrantClient:
    return QdrantClient(path=DB)


def build(client: QdrantClient, chunks: list[dict], vectors: list[dict]) -> None:
    """Rebuild from scratch, so chunks of an outdated law can never stay behind."""
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config={"dense": m.VectorParams(size=DIMENSIONS, distance=m.Distance.COSINE)},
        sparse_vectors_config={"sparse": m.SparseVectorParams()},
    )
    client.upsert(COLLECTION, [
        m.PointStruct(
            id=str(uuid.uuid5(uuid.NAMESPACE_URL, c["chunk_id"])),
            vector={"dense": v["dense"],
                    "sparse": m.SparseVector(indices=v["idx"], values=v["val"])},
            payload=c)
        for c, v in zip(chunks, vectors, strict=True)])


if __name__ == "__main__":
    from src.embed import MAX_TOKENS, embed, token_count

    chunks = [json.loads(line) for line in CHUNKS.read_text(encoding="utf-8").splitlines()]
    longest = max(token_count(c["embed_text"]) for c in chunks)
    assert longest <= MAX_TOKENS, f"a chunk has {longest} tokens and would be cut"
    client = open_db()
    build(client, chunks, embed([c["embed_text"] for c in chunks]))
    print(f"indexed {client.count(COLLECTION).count} chunks, longest {longest} tokens")
    client.close()
