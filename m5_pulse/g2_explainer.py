"""Stage G2 — Fee Explainer grounded in the M4 RAG index (ChromaDB): ≤6 facts-only bullets, 2 official links,
"Last checked" date. The topic is the fee detected in stage R4 — never chosen by hand."""
from __future__ import annotations

import json
import re
from datetime import date

from m5_pulse.common import LLMUnavailable, llm_json, out_dir, pc, rdir, write_json
from src.config import get_config
from src.guardrails import violates_output_policy

FEE_FIELD = {"exit load": "exit_load", "expense ratio": "expense_ratio", "stamp duty": "stamp_duty"}

SYSTEM = """You write a customer-facing fee explanation for a support team. Neutral, facts-only tone.
Use ONLY the CONTEXT items. No advice, no opinions, no returns/performance, no invented numbers.
Return JSON: {"bullets": [{"text": "<one factual sentence>", "chunk_ids": ["<id from CONTEXT>"]}]}
Write 3-6 bullets: what the fee is (only if CONTEXT defines it), when it applies, the exact values per scheme, where to check it."""


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+(?:\.\d+)?\s?%|\d+\s?(?:year|years|month|months|days?)\b|₹\s?[\d,]+", text, flags=re.I)


_RETRIEVER = None


def _retriever():
    global _RETRIEVER
    if _RETRIEVER is None:                       # one shared instance per process (memory)
        from src.retriever import Retriever
        _RETRIEVER = Retriever()
    return _RETRIEVER


def retrieve(fee_name: str) -> list[dict]:
    r = _retriever()
    field = FEE_FIELD.get(fee_name.lower())
    schemes = [s for s in get_config()["sources"] if s["doc_type"] == "scheme"]
    found: dict[str, dict] = {}
    if field:
        for c in r.search(f"{fee_name} of HDFC schemes", schemes, [field]):
            found[c["chunk_id"]] = c
        got = r.col.get(ids=[f"{s['id']}::fact::{field}" for s in schemes], include=["documents", "metadatas"])
        for cid, doc, meta in zip(got["ids"], got["documents"], got["metadatas"]):
            found.setdefault(cid, {"chunk_id": cid, "text": doc, "metadata": meta, "similarity": 1.0, "score": 1.0})
    for c in r.search(f"what is {fee_name}", [], []):           # definitions / section text anywhere
        if fee_name.lower().split()[0] in c["text"].lower():
            found.setdefault(c["chunk_id"], c)
    chunks = sorted(found.values(), key=lambda c: (c["metadata"].get("field") != field, -c.get("score", 0)))
    write_json(rdir() / "05_fee_retrieval.json", [{"chunk_id": c["chunk_id"], "url": c["metadata"]["url"],
                                                   "score": c.get("score"), "text": c["text"]} for c in chunks])
    return chunks


def template_bullets(fee_name: str, chunks: list[dict]) -> list[dict]:
    field = FEE_FIELD.get(fee_name.lower())
    bullets = []
    for c in chunks:  # definition sentence from a section, if the pages contain one
        if c["metadata"]["chunk_type"] == "section":
            m = re.search(rf"({re.escape(fee_name)}\s+is\b[^.]*\.)", c["text"], flags=re.I)
            if m:
                bullets.append({"text": m.group(1)[0].upper() + m.group(1)[1:], "chunk_ids": [c["chunk_id"]]})
                break
    facts = [c for c in chunks if c["metadata"].get("field") == field]
    for c in facts:
        scheme, _, rest = c["text"].partition(" — ")
        value = rest.split(": ", 1)[-1].rstrip(".")
        bullets.append({"text": f"{scheme}: {value}.", "chunk_ids": [c["chunk_id"]]})
    if facts:
        bullets.append({"text": f"Each scheme's Groww page lists the {fee_name.lower()} in its "
                                f"'Exit load, stamp duty and tax' section.", "chunk_ids": [facts[0]["chunk_id"]]})
    return bullets[: pc()["explainer_max_bullets"]]


def ground(bullets: list[dict], chunks: list[dict]) -> tuple[list[dict], list[str]]:
    by_id = {c["chunk_id"]: c for c in chunks}
    kept, dropped = [], []
    for b in bullets:
        ids = [i for i in b.get("chunk_ids", []) if i in by_id]
        ctx = " ".join(by_id[i]["text"] for i in ids)
        ok = ids and all(n.replace(" ", "") in ctx.replace(" ", "") for n in _numbers(b["text"])) \
            and not violates_output_policy(b["text"])
        (kept if ok else dropped).append({**b, "chunk_ids": ids} if ok else b["text"])
    return kept, dropped


def run(insights: dict, today: str | None = None) -> dict:
    fee = insights["fee_issue"]
    fee_name = fee["fee_name"]
    chunks = retrieve(fee_name)
    method, note, dropped = "template", "", []
    bullets = []
    if chunks:
        ctx = "\n".join(f"[{c['chunk_id']}] {c['text']}" for c in chunks[:10])
        try:
            out = llm_json(SYSTEM, f"FEE: {fee_name}\nUSER CONFUSION: {fee.get('confusion_summary', '')}\n\nCONTEXT:\n{ctx}")
            bullets, dropped = ground(out.get("bullets", []), chunks)
            bullets = bullets[: pc()["explainer_max_bullets"]]
            method = "llm"
            if len(bullets) < 3:
                note, bullets, method = "LLM bullets failed grounding; used template.", [], "template"
        except LLMUnavailable as e:
            note = f"LLM unavailable ({e}); used template."
        if not bullets:
            bullets, dropped = ground(template_bullets(fee_name, chunks), chunks)

    by_id = {c["chunk_id"]: c for c in chunks}
    urls = list(dict.fromkeys(by_id[i]["metadata"]["url"] for b in bullets for i in b["chunk_ids"]))
    sources = urls[: pc()["explainer_sources"]]
    for link in pc()["official_fallback_links"]:
        if len(sources) >= pc()["explainer_sources"]:
            break
        if link not in sources:
            sources.append(link)
    dates = [by_id[i]["metadata"].get("fetched_at", "") for b in bullets for i in b["chunk_ids"]]
    last_checked = max(dates) if dates else (today or date.today().isoformat())
    status = "ok" if len(bullets) >= 3 else "needs_review"
    if status == "needs_review":
        note += f" The indexed official pages don't cover '{fee_name}' well — add an official page for it to config.yaml sources and re-run the RAG pipeline."

    title = f"Understanding {fee_name.lower()} on Groww mutual funds"
    md = "\n".join([f"## {title}", ""] + [f"- {b['text']}" for b in bullets] +
                   ["", "**Sources:**"] + [f"- {u}" for u in sources] +
                   ["", f"Last checked: {last_checked}", "", "*Facts-only. No investment advice.*"])
    path = out_dir() / f"fee_explainer_{today or date.today().isoformat()}.md"
    path.write_text(md + "\n", encoding="utf-8")
    return {"fee_name": fee_name, "title": title, "bullets": [b["text"] for b in bullets],
            "bullet_chunks": bullets, "sources": sources, "last_checked": last_checked, "status": status,
            "markdown": md, "path": str(path), "method": method, "note": note.strip(), "dropped_bullets": dropped}
