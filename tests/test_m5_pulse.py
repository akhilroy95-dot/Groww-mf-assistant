"""Milestone 5 tests: review intelligence, pulse/explainer limits, approval gating and MCP tools.
Uses the SYNTHETIC fixture CSV (never a deliverable). LLM is disabled so results are deterministic."""
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from m5_pulse import approval, g1_pulse, g2_explainer, r3_cluster, r4_insights
from m5_pulse import run_pipeline as rp
from m5_pulse.common import LLMUnavailable
from src.config import path

CSV = "tests/fixtures/reviews_synthetic_test.csv"
pytestmark = pytest.mark.skipif(not (path("vectordb") / "chroma.sqlite3").exists(),
                                reason="vector DB not built — run python run_pipeline.py")


@pytest.fixture(scope="module")
def state():
    mp = pytest.MonkeyPatch()
    def _off(*a, **k):
        raise LLMUnavailable("disabled in tests")
    for mod in (r3_cluster, r4_insights, g2_explainer):
        mp.setattr(mod, "llm_json", _off)
    mp.setattr(g1_pulse, "generate", _off)
    st = rp.analyse(CSV, "2026-12-06")
    yield st
    mp.undo()


# ---------- Step 1: review intelligence ----------
def test_cleaning(state):
    s = state["stats"]
    assert s["out_of_window"] >= 1 and s["empty_or_short"] >= 1 and s["duplicates"] >= 1 and s["pii_masked"] >= 1


def test_pii_masked_everywhere(state):
    blob = json.dumps(state["insights"]) + state["pulse"]["markdown"] + json.dumps(state["plan"])
    assert "ABCDE1234F" not in blob and "9876543210" not in blob


def test_max_5_themes_top_3(state):
    assert 1 <= state["clusters"]["k"] <= 5
    assert len(state["insights"]["top_themes"]) == 3


def test_three_verbatim_quotes(state):
    import csv
    texts = {r["review_id"]: r["review_text"] for r in csv.DictReader(open(path("raw").parent / "reviews" / "01_clean.csv", encoding="utf-8"))}
    qs = state["insights"]["quotes"]
    assert len(qs) == 3 and len({q["review_id"] for q in qs}) == 3
    for q in qs:
        assert q["text"] in texts[q["review_id"]]


def test_fee_issue_detected_from_reviews(state):
    fee = state["insights"]["fee_issue"]
    assert fee["fee_name"] == "Exit load"
    assert fee["mention_count"] >= 3 and not fee["low_confidence"]
    assert len(fee["supporting_review_ids"]) == fee["mention_count"]


def test_fee_rules_on_explicit_mentions():
    reviews = [{"review_id": str(i), "review_text": t, "rating": 1} for i, t in enumerate([
        "exit load charged on my fund", "stamp duty deducted on sip", "why exit load on redemption",
        "money cut when I redeem my mutual fund units", "great app"])]
    out = r4_insights.detect_fee_rules(reviews)
    assert out["fee_name"] == "Exit load" and out["explicit_mentions"] == 2 and out["inferred_mentions"] == 1


# ---------- Step 2: weekly pulse ----------
def test_pulse_structure(state):
    md = state["pulse"]["markdown"]
    assert state["pulse"]["word_count"] <= 250
    assert state["pulse"]["validation_errors"] == []
    for h in g1_pulse.HEADINGS:
        assert h in md
    assert len(re.findall(r"^\d+\. ", md.split("## Action ideas")[1], flags=re.M)) == 3


def test_pulse_rejects_bad_llm_output(monkeypatch, state):
    monkeypatch.setattr(g1_pulse, "generate", lambda s, u: "## Top themes\nToo short, no quotes.")
    out = g1_pulse.run(state["insights"], "2026-12-06")
    assert out["method"] == "template" and "rejected" in out["note"] and out["validation_errors"] == []


# ---------- Step 3: fee explainer ----------
def test_explainer_limits(state):
    e = state["explainer"]
    assert e["fee_name"] == state["insights"]["fee_issue"]["fee_name"]      # derived from reviews
    assert 1 <= len(e["bullets"]) <= 6 and e["status"] == "ok"
    assert len(e["sources"]) == 2 and all(u.startswith("https://") for u in e["sources"])
    assert "Last checked: " in e["markdown"]
    assert not any(re.search(r"\byou should\b|recommend", b, re.I) for b in e["bullets"])


def test_explainer_grounding_drops_invented_numbers(state):
    chunks = g2_explainer.retrieve("Exit load")
    cid = next(c["chunk_id"] for c in chunks if c["metadata"].get("field") == "exit_load")
    kept, dropped = g2_explainer.ground([{"text": "Exit load is 3% within 2 years.", "chunk_ids": [cid]},
                                         {"text": "Exit load of 1% if redeemed within 1 year.", "chunk_ids": [cid]}], chunks)
    assert len(kept) == 1 and len(dropped) == 1


# ---------- approval gating ----------
def test_plan_has_required_fields(state):
    entry = state["plan"]["doc_entry"]
    assert list(entry) == ["date", "top_themes", "weekly_pulse", "identified_fee_issue", "explanation_bullets", "source_links"]
    assert state["plan"]["email"]["subject"] == "Weekly Product Pulse + Customer Clarification — 2026-12-06"
    body = state["plan"]["email"]["body"]
    assert "WEEKLY PRODUCT PULSE" in body and "REUSABLE SUPPORT SNIPPET" in body


def test_token_verification(state):
    plan, secret = state["plan"], "s3cret"
    tok = approval.issue_token(plan, ["append_to_doc"], "run1", secret)
    approval.verify_token(tok, "append_to_doc", plan["doc_entry"], secret)                    # ok
    with pytest.raises(PermissionError, match="not approved"):
        approval.verify_token(tok, "create_email_draft", plan["email"], secret)
    with pytest.raises(PermissionError, match="payload changed"):
        approval.verify_token(tok, "append_to_doc", {**plan["doc_entry"], "top_themes": ["x"]}, secret)
    with pytest.raises(PermissionError, match="signature"):
        approval.verify_token(tok, "append_to_doc", plan["doc_entry"], "wrong-secret")
    with pytest.raises(PermissionError, match="no approval token"):
        approval.verify_token(None, "append_to_doc", plan["doc_entry"], secret)
    old = {**tok, "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()}
    old["signature"] = approval.sign(old, secret)
    with pytest.raises(PermissionError, match="expired"):
        approval.verify_token(old, "append_to_doc", plan["doc_entry"], secret)


def test_reject_makes_zero_tool_calls(state, monkeypatch):
    called = []
    monkeypatch.setattr("m5_pulse.mcp_client.run_actions", lambda *a, **k: called.append(1))
    log = rp.execute(state, "reject")
    assert log["tool_calls"] == 0 and called == [] and log["mcp"] is None


# ---------- MCP server (real stdio round-trip) ----------
def test_mcp_server_has_no_send_tool():
    from m5_pulse.mcp_client import list_tools
    assert sorted(list_tools()) == ["append_to_doc", "create_email_draft"]


def test_mcp_refuses_unapproved_call(state):
    from m5_pulse.mcp_client import run_actions
    out = run_actions(state["plan"], {"run_id": "x"}, ["append_to_doc"], "secret")
    assert out["results"][0]["status"] == "error"


def test_mcp_approved_both_then_idempotent(state):
    notes = path("raw").parent.parent / "outputs" / "notes_log.jsonl"
    before = len(notes.read_text().splitlines()) if notes.exists() else 0
    log = rp.execute(state, "both")
    res = {r["tool"]: r for r in log["mcp"]["results"]}
    assert res["append_to_doc"]["status"] == "appended"
    assert res["create_email_draft"]["status"] == "draft_created" and res["create_email_draft"]["sent"] is False
    rows = notes.read_text().splitlines()
    assert len(rows) == before + 1
    assert set(json.loads(rows[-1])) >= {"date", "top_themes", "weekly_pulse", "identified_fee_issue",
                                         "explanation_bullets", "source_links"}
    again = rp.execute(state, "doc")                                   # same run_id → no duplicate entry
    assert again["mcp"]["results"][0]["status"] == "skipped_duplicate"
