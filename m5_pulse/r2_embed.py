"""Stage R2 — embed cleaned reviews with the same MiniLM embedder used for the M4 RAG index."""
from __future__ import annotations

import numpy as np

from m5_pulse.common import rdir, write_json
from src.embedder import get_embedder


def run(reviews: list[dict]) -> np.ndarray:
    emb = get_embedder()
    vecs = emb.encode([r["review_text"] for r in reviews])
    np.save(rdir() / "02_embeddings.npy", vecs)
    write_json(rdir() / "02_ids.json", [r["review_id"] for r in reviews])
    return vecs
