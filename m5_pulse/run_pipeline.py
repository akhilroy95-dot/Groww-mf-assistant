"""Milestone 5 orchestrator: reviews CSV → R1..R4 → G1 pulse + G2 fee explainer → APPROVAL → MCP actions.

  python -m m5_pulse.run_pipeline                                   # uses data/reviews/00_raw.csv, asks for approval
  python -m m5_pulse.run_pipeline --csv path/to/reviews.csv
  python -m m5_pulse.run_pipeline --approve reject|doc|draft|both   # non-interactive decision (for demos/tests)
"""
from __future__ import annotations

import argparse
import json
import uuid
from datetime import date, datetime, timezone

from m5_pulse import approval, g1_pulse, g2_explainer, r1_clean, r2_embed, r3_cluster, r4_insights
from m5_pulse.common import is_synthetic, runs_dir, write_json

CHOICES = {"both": ["append_to_doc", "create_email_draft"], "doc": ["append_to_doc"],
           "draft": ["create_email_draft"], "reject": []}


def analyse(csv_path=None, run_date: str | None = None, weeks: int | None = None,
            ratings: set[int] | None = None, progress=None) -> dict:
    say = progress or (lambda msg: None)
    run_date = run_date or date.today().isoformat()
    say("1/6 Cleaning reviews and masking personal details")
    clean = r1_clean.run(csv_path, weeks=weeks, ratings=ratings)
    say(f"2/6 Embedding {len(clean['reviews'])} reviews")
    vecs = r2_embed.run(clean["reviews"])
    say("3/6 Clustering into themes and naming them")
    clusters = r3_cluster.run(clean["reviews"], vecs)
    say("4/6 Ranking themes, picking quotes, detecting the fee confusion")
    insights = r4_insights.run(clean["reviews"], clusters, clean["stats"])
    say("5/6 Writing the weekly pulse")
    pulse = g1_pulse.run(insights, run_date)
    say("6/6 Writing the fee explainer from official pages")
    explainer = g2_explainer.run(insights, run_date)
    plan = approval.build_plan(insights, pulse, explainer, run_date)
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    return {"run_id": run_id, "run_date": run_date, "stats": clean["stats"], "clusters": clusters,
            "reviews": clean["reviews"],
            "insights": insights, "pulse": pulse, "explainer": explainer, "plan": plan,
            "synthetic": is_synthetic(clean["stats"]["source_csv"])}


def execute(state: dict, decision: str, approved_by: str = "operator") -> dict:
    """Records the decision; on approval issues a token and calls the MCP tools. Reject = zero tool calls."""
    actions = CHOICES[decision]
    log = {"run_id": state["run_id"], "decision": decision, "actions": actions,
           "decided_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "plan_hashes": state["plan"]["hashes"], "tool_calls": 0, "mcp": None}
    if actions:
        from m5_pulse.mcp_client import run_actions
        secret = approval.new_secret()
        token = approval.issue_token(state["plan"], actions, state["run_id"], secret, approved_by)
        log["token"] = {k: v for k, v in token.items() if k != "signature"}
        log["mcp"] = run_actions(state["plan"], token, actions, secret)
        log["tool_calls"] = len(log["mcp"]["results"])
    write_run_log(state, log)
    return log


def write_run_log(state: dict, decision_log: dict | None = None) -> None:
    write_json(runs_dir() / f"{state['run_id']}.json", {
        "run_id": state["run_id"], "run_date": state["run_date"], "synthetic_input": state["synthetic"],
        "input": state["stats"], "themes_k": state["clusters"]["k"], "silhouette": state["clusters"]["silhouette_by_k"],
        "top_themes": state["insights"]["top_themes"], "fee_issue": {k: state["insights"]["fee_issue"].get(k) for k in
                                                                     ("fee_name", "mention_count", "method", "low_confidence")},
        "pulse": {k: state["pulse"][k] for k in ("path", "word_count", "method", "note", "validation_errors")},
        "explainer": {k: state["explainer"][k] for k in ("path", "status", "method", "note", "sources", "last_checked")},
        "approval": decision_log,
    })


def preview(state: dict) -> str:
    p = state["plan"]
    warn = "\n⚠️  SYNTHETIC TEST INPUT — not real reviews; do not use as a deliverable.\n" if state["synthetic"] else ""
    return "\n".join([
        "=" * 72, "APPROVAL REQUIRED — nothing has been written yet", "=" * 72, warn,
        f"Fee issue: {state['insights']['fee_issue']['fee_name']} "
        f"({state['insights']['fee_issue']['mention_count']} reviews)", "",
        "ACTION 1 — append_to_doc(entry):", json.dumps(p["doc_entry"], indent=2, ensure_ascii=False)[:2500], "",
        "ACTION 2 — create_email_draft (draft only, never sent):",
        f"  To: {p['email']['to'] or '(not set)'}", f"  Subject: {p['email']['subject']}",
        f"  Body: {len(p['email']['body'].split())} words (pulse + support snippet)", "=" * 72])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--date")
    ap.add_argument("--approve", choices=list(CHOICES))
    a = ap.parse_args()

    state = analyse(a.csv, a.date)
    ins = state["insights"]
    print(f"\nReviews analysed: {ins['total_reviews']} ({ins['window']['start']} → {ins['window']['end']})")
    print(f"Themes (k={state['clusters']['k']}): " + ", ".join(t['name'] for t in ins['themes']))
    print(f"Top 3: {ins['top_themes']}")
    print(f"Fee issue: {ins['fee_issue']['fee_name']} — {ins['fee_issue']['mention_count']} reviews")
    print(f"\n{state['pulse']['markdown']}\n\n({state['pulse']['word_count']} words → {state['pulse']['path']})")
    print(f"\n{state['explainer']['markdown']}\n(→ {state['explainer']['path']})\n")
    print(preview(state))

    decision = a.approve
    if decision is None:
        ans = input("Approve? [b]oth / [d]oc only / d[r]aft only / [n]o: ").strip().lower()
        decision = {"b": "both", "d": "doc", "r": "draft"}.get(ans[:1], "reject")
    log = execute(state, decision)
    print(f"\nDecision: {decision} → tool calls: {log['tool_calls']}")
    if log["mcp"]:
        print(f"MCP server tools: {log['mcp']['server_tools']}")
        for r in log["mcp"]["results"]:
            print(f"  {r['tool']}: {r}")
    print(f"Run log: runs/{state['run_id']}.json")


if __name__ == "__main__":
    main()
