"""MCP server (stdio) exposing two approval-gated tools:

  append_to_doc(entry, token)                  → appends a dated entry to the notes doc
  create_email_draft(subject, body, to, token) → creates an email DRAFT (never sent; no send tool exists)

Every call must carry an approval token signed with MCP_APPROVAL_SECRET (set by the client for this session)
and bound to the SHA-256 of the exact payload. Backends: local files (default). See README for Google Docs/Gmail.

Run standalone (e.g. for an MCP inspector):  python -m mcp_server.server
"""
from __future__ import annotations

import json
import os
import sys
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP  # noqa: E402

from m5_pulse.approval import verify_token  # noqa: E402
from src.config import get_config  # noqa: E402

mcp = FastMCP("groww-pulse-tools")
SECRET = os.getenv("MCP_APPROVAL_SECRET", "")
REQUIRED_FIELDS = ["date", "top_themes", "weekly_pulse", "identified_fee_issue", "explanation_bullets", "source_links"]


def _cfg() -> dict:
    return get_config()["mcp"]


def _render_entry(entry: dict, run_id: str) -> str:
    lines = [f"\n---\n\n## {entry['date']} — Weekly Product Pulse (run {run_id})", "",
             f"**Top themes:** {', '.join(entry['top_themes'])}", "",
             f"**Identified fee issue:** {entry['identified_fee_issue']}", "",
             "### Weekly pulse", "", entry["weekly_pulse"], "",
             "### Fee explanation (support snippet)", ""]
    lines += [f"- {b}" for b in entry["explanation_bullets"]]
    lines += ["", "**Source links:** " + " · ".join(entry["source_links"]), ""]
    return "\n".join(lines)


@mcp.tool()
def append_to_doc(entry: dict, token: dict) -> dict:
    """Append the weekly pulse entry {date, top_themes, weekly_pulse, identified_fee_issue, explanation_bullets,
    source_links} to the internal notes document. Requires a valid approval token."""
    verify_token(token, "append_to_doc", entry, SECRET)
    missing = [f for f in REQUIRED_FIELDS if f not in entry]
    if missing:
        raise ValueError(f"entry missing fields: {missing}")
    cfg = _cfg()
    if cfg["doc_backend"] != "local":
        raise NotImplementedError(f"doc_backend '{cfg['doc_backend']}' not configured — see README")
    md_path, jl_path = ROOT / cfg["notes_md"], ROOT / cfg["notes_jsonl"]
    md_path.parent.mkdir(parents=True, exist_ok=True)
    run_id = token["run_id"]
    if jl_path.exists():  # idempotency: one entry per run
        for line in jl_path.read_text(encoding="utf-8").splitlines():
            if line.strip() and json.loads(line).get("run_id") == run_id:
                return {"status": "skipped_duplicate", "doc": str(md_path.relative_to(ROOT)), "run_id": run_id}
    if not md_path.exists():
        md_path.write_text("# Groww MF — Weekly Pulse Notes (append-only log)\n", encoding="utf-8")
    with open(md_path, "a", encoding="utf-8") as f:
        f.write(_render_entry(entry, run_id))
    with open(jl_path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"run_id": run_id, "approved_at": token["approved_at"], **entry}, ensure_ascii=False) + "\n")
    return {"status": "appended", "doc": str(md_path.relative_to(ROOT)), "run_id": run_id}


@mcp.tool()
def create_email_draft(subject: str, body: str, to: str, token: dict) -> dict:
    """Create an email DRAFT with the given subject/body. Never sends. Requires a valid approval token."""
    verify_token(token, "create_email_draft", {"to": to, "subject": subject, "body": body}, SECRET)
    cfg = _cfg()
    if cfg["email_backend"] != "local":
        raise NotImplementedError(f"email_backend '{cfg['email_backend']}' not configured — see README")
    out = ROOT / get_config()["pulse"]["out_dir"]
    out.mkdir(parents=True, exist_ok=True)
    stem = f"email_draft_{subject.rsplit('— ', 1)[-1].strip()}_{token['run_id'][-6:]}"
    (out / f"{stem}.md").write_text(f"**To:** {to or '(not set)'}\n**Subject:** {subject}\n**Status:** DRAFT — not sent\n\n{body}\n",
                                    encoding="utf-8")
    msg = EmailMessage()
    msg["To"], msg["Subject"], msg["X-Unsent"] = to, subject, "1"   # X-Unsent: opens as a draft in Outlook/Mail
    msg.set_content(body)
    (out / f"{stem}.eml").write_bytes(bytes(msg))
    return {"status": "draft_created", "sent": False, "files": [f"{out.name}/{stem}.md", f"{out.name}/{stem}.eml"]}


if __name__ == "__main__":
    mcp.run()  # stdio transport
