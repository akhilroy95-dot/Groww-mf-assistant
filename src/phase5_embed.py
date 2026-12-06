"""Phase 5 — Embedding chunks with sentence-transformers/all-MiniLM-L6-v2.

Run: python -m src.phase5_embed
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

import numpy as np

from src.config import ROOT, get_config, path, write_json
from src.embedder import get_embedder
from src.phase4_chunk import load_chunks


def main() -> np.ndarray:
    ec = get_config()["embedding"]
    out = path("embeddings")
    out.mkdir(parents=True, exist_ok=True)
    chunks = load_chunks()

    emb = get_embedder()
    print(f"Phase 5 — embedding {len(chunks)} chunks with {ec['model']} (backend={emb.backend})")
    t0 = time.time()
    vecs = emb.encode([c["text"] for c in chunks])
    secs = time.time() - t0

    assert vecs.shape == (len(chunks), ec["dim"]), f"unexpected shape {vecs.shape}"
    norms = np.linalg.norm(vecs, axis=1)
    np.save(out / "embeddings.npy", vecs)
    write_json(out / "ids.json", [c["chunk_id"] for c in chunks])
    write_json(out / "embedding_meta.json", {
        "model": ec["model"], "backend": emb.backend, "dim": int(vecs.shape[1]), "count": int(vecs.shape[0]),
        "normalized": ec["normalize"], "norm_min": round(float(norms.min()), 4), "norm_max": round(float(norms.max()), 4),
        "seconds": round(secs, 2), "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    print(f"  ✓ shape={vecs.shape}  norms∈[{norms.min():.3f}, {norms.max():.3f}]  {secs:.1f}s")
    print(f"  → saved {out.relative_to(ROOT)}/embeddings.npy, ids.json, embedding_meta.json")
    return vecs


if __name__ == "__main__":
    main()
