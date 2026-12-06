"""Phase 6 — Storing chunks + precomputed embeddings in ChromaDB.

Run: python -m src.phase6_store
"""
from __future__ import annotations

import chromadb
import numpy as np

from src.config import ROOT, get_config, path, read_json
from src.phase4_chunk import load_chunks


def get_client() -> chromadb.ClientAPI:
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(path("vectordb")), settings=Settings(anonymized_telemetry=False))


def get_collection(create: bool = False):
    cfg = get_config()
    vc, ec = cfg["vector_db"], cfg["embedding"]
    client = get_client()
    if create:
        try:
            client.delete_collection(vc["collection"])
        except Exception:
            pass
        return client.create_collection(
            vc["collection"],
            metadata={"hnsw:space": vc["distance"], "embedding_model": ec["model"]},
            embedding_function=None,
        )
    col = client.get_collection(vc["collection"], embedding_function=None)
    stored = (col.metadata or {}).get("embedding_model")
    if stored and stored != ec["model"]:
        raise RuntimeError(f"Collection was built with {stored}, but config uses {ec['model']}. Re-run ingestion.")
    return col


def main() -> int:
    vc = get_config()["vector_db"]
    chunks = load_chunks()
    emb_dir = path("embeddings")
    vecs = np.load(emb_dir / "embeddings.npy")
    ids = read_json(emb_dir / "ids.json")
    if ids != [c["chunk_id"] for c in chunks]:
        raise RuntimeError("embeddings/ids.json does not match chunks.jsonl — re-run phase 5")

    print(f"Phase 6 — storing {len(chunks)} chunks in ChromaDB collection '{vc['collection']}'")
    col = get_collection(create=True)
    bs = vc["batch_size"]
    for i in range(0, len(chunks), bs):
        batch = chunks[i:i + bs]
        col.add(
            ids=[c["chunk_id"] for c in batch],
            embeddings=vecs[i:i + bs].tolist(),
            documents=[c["text"] for c in batch],
            metadatas=[c["metadata"] for c in batch],
        )
    n = col.count()
    print(f"  ✓ collection.count() = {n}")
    print(f"  → persisted at {path('vectordb').relative_to(ROOT)}/")
    return n


if __name__ == "__main__":
    main()
