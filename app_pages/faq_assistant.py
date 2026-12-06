"""Milestone 4 page — Groww MF FAQ Assistant (RAG). Loaded by streamlit_app.py."""
from __future__ import annotations

import json

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_config, path
from src.llm import provider_info

cfg = get_config()

TYPE_BADGE = {
    "answer": ("✅", "Answer"), "refusal": ("🛑", "Facts only"), "performance": ("📄", "No performance claims"),
    "pii": ("🔒", "Personal data blocked"), "not_found": ("🔎", "Not in sources"),
    "out_of_scope": ("↩️", "Out of scope"), "clarify": ("❓", "Need a detail"), "error": ("⚠️", "Error"),
}


@st.cache_resource(show_spinner="Loading embedding model and vector DB…")
def load_retriever():
    from src.retriever import Retriever
    return Retriever()


def read_json(rel: str, key: str):
    try:
        return json.loads((path(key) / rel).read_text(encoding="utf-8"))
    except Exception:
        return None


# ---------------- sidebar ----------------
with st.sidebar:
    st.subheader("Scope")
    for s in cfg["sources"]:
        st.markdown(f"- [{s['scheme']}]({s['url']})")
    st.caption("Sources: official public Groww pages for HDFC Mutual Fund (AMC + 4 schemes).")

    st.subheader("Settings in use")
    info = provider_info()
    st.markdown(f"**LLM:** `{info['provider']}` · `{info['model'] or 'not set'}`")
    if not info["has_key"]:
        st.warning(f"{info['key_env']} not set in .env — using extractive answers from retrieved chunks.")
    st.markdown(f"**Embedding:** `{cfg['embedding']['model']}`")
    st.markdown(f"**Vector DB:** ChromaDB · `{cfg['vector_db']['collection']}`")
    vr = read_json("verify_report.json", "vectordb")
    if vr:
        st.markdown(f"**Chunks in DB:** {vr['vectors_in_db']} / {vr['chunks_in_jsonl']} "
                    f"{'✅' if vr['all_chunks_present'] else '⚠️'}")
    show_chunks = st.toggle("Show retrieved chunks", value=False)

    with st.expander("RAG pipeline stages"):
        stages = [
            ("1 · Scrape → data/01_raw/manifest.json", "manifest.json", "raw"),
            ("2 · Load → data/02_loaded/load_report.json", "load_report.json", "loaded"),
            ("3 · Chunk → data/03_chunks/chunk_stats.json", "chunk_stats.json", "chunks"),
            ("4 · Embed → data/04_embeddings/embedding_meta.json", "embedding_meta.json", "embeddings"),
            ("5 · Store → data/05_vectordb/verify_report.json", "verify_report.json", "vectordb"),
        ]
        for label, fname, key in stages:
            st.markdown(f"**{label}**")
            data = read_json(fname, key)
            st.json(data if data is not None else {"status": "not generated yet"}, expanded=False)

    if st.button("Clear chat"):
        st.session_state.messages = []

# ---------------- main ----------------
st.title("📘 Groww MF FAQ Assistant")
st.write(cfg["project"]["welcome"])
st.info(f"**{cfg['project']['disclaimer']}** Answers come only from official public pages, with one source link.")

try:
    retriever = load_retriever()
except Exception as e:
    st.error(f"Vector DB not ready: {e}\n\nRun `python run_pipeline.py` first.")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []  # kept in memory for this session only

st.caption("Try an example:")
cols = st.columns(len(cfg["examples"]))
clicked = None
for col, ex in zip(cols, cfg["examples"]):
    if col.button(ex, width="stretch"):
        clicked = ex


def render(msg: dict) -> None:
    a = msg["answer"]
    icon, label = TYPE_BADGE.get(a["type"], ("ℹ️", a["type"]))
    st.markdown(f"{icon} **{label}**")
    st.markdown(a["text"])
    st.markdown(f"**Source:** [{a['source_url']}]({a['source_url']})")
    st.caption(f"Last updated from sources: {a['last_updated']}"
               + ("" if a["used_llm"] or a["type"] != "answer" else " · extractive answer (no LLM)"))
    if show_chunks and a.get("chunks"):
        with st.expander(f"Retrieved chunks ({len(a['chunks'])})"):
            for c in a["chunks"]:
                st.markdown(f"`{c['chunk_id']}` · sim {c['similarity']:.3f} · score {c['score']:.3f}")
                st.code(c["text"], language=None)


for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            render(m)
        else:
            st.markdown(m["content"])

question = st.chat_input("Ask a factual question, e.g. 'Exit load of HDFC Mid Cap?'") or clicked
if question:
    from src import guardrails as g
    from src.retriever import log_query

    shown = "🔒 *(message hidden — it contained personal details)*" if g.detect_pii(question) else question
    st.session_state.messages.append({"role": "user", "content": shown})
    with st.chat_message("user"):
        st.markdown(shown)
    with st.chat_message("assistant"):
        with st.spinner("Searching official sources…"):
            ans = retriever.answer(question)
        log_query(question, ans)
        msg = {"role": "assistant", "answer": ans.to_dict()}
        render(msg)
    st.session_state.messages.append(msg)

st.divider()
st.caption(f"{cfg['project']['disclaimer']} This assistant does not provide investment advice, "
           "recommendations or performance comparisons. Mutual fund investments are subject to market risks; "
           "read all scheme-related documents carefully.")
