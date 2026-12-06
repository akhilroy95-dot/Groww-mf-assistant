"""Milestone 5 page — Review Intelligence → Weekly Pulse → Fee Explainer → APPROVAL → MCP actions."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from src.config import get_config  # noqa: E402
from src.llm import provider_info  # noqa: E402

st.set_page_config(page_title="Weekly Pulse · Groww MF", page_icon="📊", layout="wide")
cfg = get_config()
REAL_CSV = ROOT / cfg["reviews"]["raw_csv"]
SYN_CSV = ROOT / "tests/fixtures/reviews_synthetic_test.csv"

st.title("📊 Weekly Product Pulse + Fee Explainer")
st.caption("Reviews CSV → themes → weekly pulse → fee explainer → **your approval** → MCP: append to notes doc + email draft")

# ---------------- input ----------------
with st.sidebar:
    st.subheader("1 · Reviews CSV")
    options = ["Fetch latest from Google Play"]
    if REAL_CSV.exists():
        options.append(f"Saved Play Store reviews ({REAL_CSV.relative_to(ROOT)})")
    options += ["Upload a CSV", "Synthetic test data (demo only)"]
    choice = st.radio("Source", options, index=0)
    upload = st.file_uploader("CSV with review_id, date, rating, review_text", type="csv") if choice == "Upload a CSV" else None
    if choice.startswith("Fetch"):
        st.caption(f"Downloads public Groww reviews from the last {cfg['reviews']['window_weeks']} weeks "
                   f"(up to {cfg['reviews']['max_reviews']}). Takes ~30–60 s.")
    info = provider_info()
    st.subheader("LLM")
    st.markdown(f"`{info['provider']}` · `{info['model'] or 'not set'}`")
    if not info["has_key"]:
        st.warning("No API key: themes, pulse and explainer use rule-based fallbacks.")
    run_clicked = st.button("▶ Run analysis", type="primary", width="stretch")


def csv_path() -> Path | None:
    if choice.startswith("Fetch"):
        from m5_pulse.fetch import fetch_reviews
        box = st.empty()
        try:
            with st.spinner("Fetching Groww reviews from Google Play…"):
                p = fetch_reviews(progress=lambda n: box.caption(f"{n} reviews fetched…"))
            box.empty()
            return p
        except Exception as e:
            st.error(f"Could not fetch reviews from Google Play: {e}. Try 'Upload a CSV' instead.")
            return None
    if choice.startswith("Saved"):
        return REAL_CSV
    if choice.startswith("Synthetic"):
        return SYN_CSV
    if upload is not None:
        tmp = Path(tempfile.gettempdir()) / f"uploaded_reviews_{upload.file_id}.csv"
        tmp.write_bytes(upload.getvalue())
        return tmp
    return None


if run_clicked:
    p = csv_path()
    if p is None:
        if choice == "Upload a CSV":
            st.error("Upload a CSV first.")
    else:
        from m5_pulse.run_pipeline import analyse
        with st.spinner("Cleaning, embedding, clustering, detecting fee confusion, writing outputs…"):
            try:
                st.session_state.pulse_state = analyse(p)
                st.session_state.pulse_decision = None
            except Exception as e:
                st.error(f"Pipeline failed: {e}")

state = st.session_state.get("pulse_state")
if not state:
    st.info("Pick a CSV in the sidebar and click **Run analysis**.")
    st.stop()

ins, pulse, exp, plan = state["insights"], state["pulse"], state["explainer"], state["plan"]
if state["synthetic"]:
    st.warning("⚠️ SYNTHETIC test input — not real user reviews. Use the real Play Store CSV for deliverables.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Reviews analysed", ins["total_reviews"])
c2.metric("Themes (k)", state["clusters"]["k"])
c3.metric("Avg rating", ins["avg_rating"])
c4.metric("Fee issue", ins["fee_issue"]["fee_name"], f"{ins['fee_issue']['mention_count']} reviews", delta_color="off")

tab1, tab2, tab3, tab4 = st.tabs(["Step 1 · Review intelligence", "Step 2 · Weekly pulse",
                                  "Step 3 · Fee explainer", "Approval & MCP actions"])

with tab1:
    st.markdown(f"**Window:** {ins['window']['start']} → {ins['window']['end']} · **Source:** `{ins['source_csv']}`")
    raw = ROOT / ins["source_csv"] if not Path(ins["source_csv"]).is_absolute() else Path(ins["source_csv"])
    if raw.exists():
        st.download_button("Download reviews CSV used", raw.read_bytes(), file_name="groww_reviews.csv")
    with st.expander("R1 · Cleaning stats"):
        st.json(state["stats"])
    st.markdown(f"**Themes** (k chosen by silhouette: {state['clusters']['silhouette_by_k']}, naming: {ins['theme_naming']})")
    st.dataframe([{"theme": t["name"], "reviews": t["review_count"], "% negative": round(t["neg_share"] * 100),
                   "avg ★": t["avg_rating"], "score": t["score"], "top terms": ", ".join(t["top_terms"][:5])}
                  for t in ins["themes"]], width="stretch", hide_index=True)
    st.markdown("**Top 3 themes:** " + " · ".join(ins["top_themes"]))
    st.markdown("**3 real user quotes** (verbatim, PII-masked)")
    for q in ins["quotes"]:
        st.markdown(f"> {q['text']}  \n— {q['rating']}★ · {q['theme']} · `{q['review_id']}`")
    fee = ins["fee_issue"]
    st.markdown(f"**Recurring fee confusion:** **{fee['fee_name']}** — {fee['mention_count']} reviews "
                f"(method: {fee['method']}{', LOW CONFIDENCE' if fee['low_confidence'] else ''})")
    st.caption(fee.get("confusion_summary", ""))
    with st.expander("Evidence reviews"):
        for e in fee["evidence"]:
            st.markdown(f"- {e['rating']}★ · {e['text']}")

with tab2:
    st.markdown(pulse["markdown"])
    st.caption(f"{pulse['word_count']} words (limit 250) · method: {pulse['method']} · saved to `{Path(pulse['path']).name}`"
               + (f" · {pulse['note']}" if pulse["note"] else ""))
    st.download_button("Download weekly_pulse.md", pulse["markdown"], file_name=Path(pulse["path"]).name)

with tab3:
    st.markdown(exp["markdown"])
    st.caption(f"{len(exp['bullets'])} bullets (limit 6) · status: {exp['status']} · method: {exp['method']}"
               + (f" · {exp['note']}" if exp["note"] else ""))
    st.download_button("Download fee_explainer.md", exp["markdown"], file_name=Path(exp["path"]).name)

with tab4:
    if st.session_state.get("pulse_decision") is None:
        st.subheader("Approval required — nothing has been written yet")
    else:
        st.subheader("Decision recorded")
    a, b = st.columns(2)
    with a:
        st.markdown("**Action 1 · `append_to_doc`** → `outputs/notes_log.md`")
        st.json(plan["doc_entry"], expanded=False)
    with b:
        st.markdown("**Action 2 · `create_email_draft`** → draft only, never sent")
        st.text_input("Subject", plan["email"]["subject"], disabled=True)
        st.text_area("Body", plan["email"]["body"], height=260, disabled=True)

    decision = st.session_state.get("pulse_decision")
    if decision is None:
        b1, b2, b3, b4 = st.columns(4)
        picked = None
        if b1.button("✅ Approve both", type="primary", width="stretch"):
            picked = "both"
        if b2.button("Approve doc only", width="stretch"):
            picked = "doc"
        if b3.button("Approve draft only", width="stretch"):
            picked = "draft"
        if b4.button("❌ Reject", width="stretch"):
            picked = "reject"
        if picked:
            from m5_pulse.run_pipeline import execute
            with st.spinner("Calling MCP tools…" if picked != "reject" else "Recording rejection…"):
                st.session_state.pulse_decision = execute(state, picked)
            st.rerun()
    else:
        st.markdown(f"**Decision:** `{decision['decision']}` · tool calls: **{decision['tool_calls']}** · "
                    f"run log: `runs/{state['run_id']}.json`")
        if decision["mcp"]:
            st.markdown(f"MCP server tools available: `{decision['mcp']['server_tools']}` (no send tool)")
            for r in decision["mcp"]["results"]:
                (st.success if r.get("status") in ("appended", "draft_created", "skipped_duplicate") else st.error)(
                    f"{r['tool']}: {json.dumps({k: v for k, v in r.items() if k != 'tool'})}")
            notes = ROOT / cfg["mcp"]["notes_md"]
            if notes.exists():
                with st.expander("Notes doc (latest appended entry)"):
                    st.markdown(notes.read_text(encoding="utf-8").split("\n---\n")[-1])
        else:
            st.info("Rejected — no MCP tool was called.")
        if st.button("Start a new approval for this run"):
            st.session_state.pulse_decision = None
            st.rerun()
