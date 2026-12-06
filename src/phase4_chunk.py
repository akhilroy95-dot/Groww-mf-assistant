"""Phase 4 — Chunking (hybrid: fact chunks + heading-based section chunks).

* Fact chunk   : one per extracted fact, as a self-contained sentence prefixed with the scheme name.
* Section chunk: one per heading; long sections split on paragraph -> sentence with overlap.

Run: python -m src.phase4_chunk
"""
from __future__ import annotations

import json
import re
from statistics import mean

from src.config import ROOT, get_config, path, read_json, write_json


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def split_text(text: str, max_chars: int, overlap: int) -> list[str]:
    """Recursive split: paragraphs, then sentences, packed up to max_chars with overlap."""
    if len(text) <= max_chars:
        return [text]
    units: list[str] = []
    for para in re.split(r"\n{1,}", text):
        if len(para) <= max_chars:
            units.append(para)
        else:
            units.extend(s for s in re.split(r"(?<=[.!?])\s+", para) if s)
    chunks, cur = [], ""
    for u in units:
        if len(u) > max_chars:  # very long sentence: hard wrap
            for i in range(0, len(u), max_chars - overlap):
                chunks.append(u[i:i + max_chars])
            continue
        if len(cur) + len(u) + 1 > max_chars and cur:
            chunks.append(cur.strip())
            cur = cur[-overlap:] + " " + u if overlap else u
        else:
            cur = f"{cur}\n{u}" if cur else u
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def chunk_document(doc: dict, cc: dict) -> list[dict]:
    base_meta = {"doc_id": doc["doc_id"], "url": doc["url"], "scheme": doc["scheme"],
                 "doc_type": doc["doc_type"], "fetched_at": doc["fetched_at"]}
    chunks: list[dict] = []

    if cc["fact_chunks"]:
        for field, value in doc["facts"].items():
            label = doc["fact_labels"].get(field, field.replace("_", " ").title())
            chunks.append({
                "chunk_id": f"{doc['doc_id']}::fact::{field}",
                "text": f"{doc['scheme']} — {label}: {value}",
                "metadata": {**base_meta, "chunk_type": "fact", "field": field, "section": label},
            })

    for si, sec in enumerate(doc["sections"]):
        body = sec["text"].strip()
        if not body:
            continue
        for pi, piece in enumerate(split_text(body, cc["section_max_chars"], cc["section_overlap_chars"])):
            text = f"{doc['scheme']} — {sec['heading']}:\n{piece}"
            if len(piece) < cc["min_chunk_chars"]:
                continue
            chunks.append({
                "chunk_id": f"{doc['doc_id']}::sec{si:02d}::{pi:02d}",
                "text": text,
                "metadata": {**base_meta, "chunk_type": "section", "field": "", "section": sec["heading"]},
            })
    return chunks


def main() -> list[dict]:
    cfg = get_config()
    cc = cfg["chunking"]
    in_dir, out = path("loaded"), path("chunks")
    out.mkdir(parents=True, exist_ok=True)

    all_chunks, seen = [], set()
    per_doc = {}
    print(f"Phase 4 — chunking (strategy={cc['strategy']}, max={cc['section_max_chars']}, overlap={cc['section_overlap_chars']})")
    for src in cfg["sources"]:
        f = in_dir / f"{src['id']}.json"
        if not f.exists():
            print(f"  ✗ {src['id']:<16} no loaded document")
            continue
        doc = read_json(f)
        kept = []
        fact_contents = set()
        for ch in chunk_document(doc, cc):
            content = _norm(ch["text"].split(":", 1)[-1])
            if ch["metadata"]["chunk_type"] == "fact":
                fact_contents.add(content)
            elif content in fact_contents:  # section that only repeats a fact (e.g. "Exit load" heading)
                continue
            # dedupe within the same document only — identical facts on different schemes are kept
            key = (doc["doc_id"], ch["metadata"]["chunk_type"], ch["metadata"]["field"],
                   _norm(ch["text"].split(":", 1)[-1]))
            if key in seen:
                continue
            seen.add(key)
            kept.append(ch)
        all_chunks.extend(kept)
        n_fact = sum(c["metadata"]["chunk_type"] == "fact" for c in kept)
        per_doc[src["id"]] = {"fact": n_fact, "section": len(kept) - n_fact}
        print(f"  ✓ {src['id']:<16} fact={n_fact:>2}  section={len(kept) - n_fact:>2}")

    ids = [c["chunk_id"] for c in all_chunks]
    assert len(ids) == len(set(ids)), "duplicate chunk ids"
    with open(out / "chunks.jsonl", "w", encoding="utf-8") as fh:
        for c in all_chunks:
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    lens = [len(c["text"]) for c in all_chunks] or [0]
    stats = {"strategy": cc["strategy"], "total_chunks": len(all_chunks), "per_doc": per_doc,
             "length_chars": {"min": min(lens), "avg": round(mean(lens)), "max": max(lens)}}
    write_json(out / "chunk_stats.json", stats)
    print(f"  → {len(all_chunks)} chunks written to {out.relative_to(ROOT)}/chunks.jsonl (chunk_stats.json written)")
    return all_chunks


def load_chunks() -> list[dict]:
    with open(path("chunks") / "chunks.jsonl", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


if __name__ == "__main__":
    main()
