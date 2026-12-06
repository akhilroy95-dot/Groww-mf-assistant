"""Checks that every chunk from chunks.jsonl is present in ChromaDB with the right vector.

Run: python -m src.verify_vectordb
"""
from __future__ import annotations

import numpy as np

from src.config import get_config, path, read_json, write_json
from src.phase4_chunk import load_chunks
from src.phase6_store import get_collection


def main() -> dict:
    chunks = load_chunks()
    vecs = np.load(path("embeddings") / "embeddings.npy")
    emb_ids = read_json(path("embeddings") / "ids.json")
    col = get_collection()

    chunk_ids = [c["chunk_id"] for c in chunks]
    got = col.get(include=["embeddings", "documents", "metadatas"])
    db_ids = got["ids"]
    db_vec = {i: np.asarray(e, dtype=np.float32) for i, e in zip(db_ids, got["embeddings"])}
    db_doc = dict(zip(db_ids, got["documents"]))

    missing = sorted(set(chunk_ids) - set(db_ids))
    extra = sorted(set(db_ids) - set(chunk_ids))
    text_mismatch = [c["chunk_id"] for c in chunks if c["chunk_id"] in db_doc and db_doc[c["chunk_id"]] != c["text"]]
    vec_mismatch = [cid for k, cid in enumerate(emb_ids)
                    if cid in db_vec and not np.allclose(db_vec[cid], vecs[k], atol=1e-5)]

    # self-retrieval: each chunk's own vector should return itself as top-1
    res = col.query(query_embeddings=vecs.tolist(), n_results=1)
    self_hits = sum(1 for k, r in enumerate(res["ids"]) if r and r[0] == emb_ids[k])

    per_doc = {}
    for c in chunks:
        d = c["metadata"]["doc_id"]
        per_doc.setdefault(d, {"chunks": 0, "in_db": 0})
        per_doc[d]["chunks"] += 1
        per_doc[d]["in_db"] += c["chunk_id"] in db_vec

    report = {
        "collection": get_config()["vector_db"]["collection"],
        "chunks_in_jsonl": len(chunk_ids), "vectors_in_db": col.count(),
        "missing_in_db": missing, "extra_in_db": extra,
        "text_mismatch": text_mismatch, "vector_mismatch": vec_mismatch,
        "self_retrieval_top1": f"{self_hits}/{len(emb_ids)}",
        "per_doc": per_doc,
        "all_chunks_present": not missing and not extra and col.count() == len(chunk_ids),
    }
    write_json(path("vectordb") / "verify_report.json", report)

    print("Vector DB verification")
    print(f"  chunks.jsonl      : {report['chunks_in_jsonl']}")
    print(f"  ChromaDB count    : {report['vectors_in_db']}")
    print(f"  missing / extra   : {len(missing)} / {len(extra)}")
    print(f"  text / vector diff: {len(text_mismatch)} / {len(vec_mismatch)}")
    print(f"  self-retrieval    : {report['self_retrieval_top1']}")
    for d, v in per_doc.items():
        print(f"    {d:<16} {v['in_db']}/{v['chunks']}")
    print(f"  ALL CHUNKS PRESENT: {report['all_chunks_present']}")
    return report


if __name__ == "__main__":
    main()
