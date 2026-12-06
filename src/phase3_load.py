"""Phase 3 — Loading documents.

Turns each raw HTML page from data/01_raw into a clean structured JSON document:
title, scheme, sections (heading + text) and extracted fact fields.

Run: python -m src.phase3_load
"""
from __future__ import annotations

import json
import re
from typing import Any

from bs4 import BeautifulSoup

from src.config import ROOT, get_config, path, read_json, write_json

H_MARK = "␞H␞"  # marker inserted before each heading

SCHEME_FIELDS = ["expense_ratio", "exit_load", "min_sip", "min_lumpsum", "lock_in", "riskometer",
                 "benchmark", "fund_size", "launch_date", "stamp_duty", "tax_implication"]
OPTIONAL_FIELDS = {"lock_in"}  # only ELSS schemes have a lock-in
AMC_FIELDS = ["total_aum", "num_schemes", "incorporation_date", "sebi_approval", "address"]

from src.labels import LABELS  # noqa: E402

# Regexes run over the visible page text (newline separated). First match wins.
PATTERNS: dict[str, list[str]] = {
    "expense_ratio": [r"Expense ratio[^0-9%\n]{0,40}\n?[^0-9%\n]{0,20}(\d{1,2}\.\d{1,2}\s?%)"],
    "exit_load": [r"(Exit load of [^\n]*?(?:years?|months?|days?)\b\.?)",
                  r"Exit load\s*[:\-]?\s*\n?\s*(Nil|NIL|None)\b"],
    "min_sip": [r"Min\.?\s*SIP(?:\s*amount)?[^₹\d\n]{0,30}\n?\s*(₹\s?[\d,]+)"],
    "min_lumpsum": [r"Min\.?\s*for\s*1st\s*investment[^₹\d\n]{0,30}\n?\s*(₹\s?[\d,]+)"],
    "lock_in": [r"(\d+\s?Y(?:ears?)?)\s*Lock-?\s?in", r"Lock-?\s?in(?: period)?\s*[:\-]?\s*\n?\s*(\d+\s?(?:years?|Y))"],
    "riskometer": [r"\b(Very High|Moderately High|Low to Moderate|Moderate|High|Low)\s+Risk\b"],
    "benchmark": [r"(?:Fund benchmark|Benchmark)\s*[:\-]?\s*\n?\s*([A-Z][A-Za-z0-9&.\- ]{3,80}?(?:Index|TRI))"],
    "fund_size": [r"Fund size(?:\s*\(Cr\))?[^₹\d\n]{0,20}\n?\s*(₹\s?[\d,]+(?:\.\d+)?\s?Cr)"],
    "launch_date": [r"(?:Launch date|Launched on|made available to investors on)\s*:?\s*\n?\s*(\d{1,2}\s\w{3,9}\s\d{4})"],
    "stamp_duty": [r"(Stamp duty on investment\s*:?\s*\n?\s*[\d.]+\s?%[^\n]*)"],
    "tax_implication": [r"(If you redeem within one year[^\n]*?\.(?=\s|$)(?:\s*If you redeem after one year[^\n]*?\.(?=\s|$))?)"],
    "total_aum": [r"(?:Total AUM|AUM)[^₹\d\n]{0,40}\n?\s*(₹\s?[\d,]+(?:\.\d+)?\s?Cr)"],
    "num_schemes": [r"(?:No\.? of schemes|Number of schemes|Total schemes)\s*[:\-]?\s*\n?\s*(\d{1,4})"],
    "incorporation_date": [r"Date of Incorporation\s*[:\-]?\s*\n?\s*(\d{1,2}\s\w{3,9}\s\d{4})"],
    "sebi_approval": [r"(?:Date of SEBI approval|SEBI approval)[^\d\n]{0,20}\n?\s*(\d{1,2}\s\w{3,9}\s\d{4})"],
    "address": [r"Address\s*[:\-]?\s*\n?\s*([^\n]{15,200}\d{6})"],
}

# Keys to look for in Next.js __NEXT_DATA__ JSON (used only if the regex found nothing)
NEXT_KEYS = {
    "expense_ratio": ["expense_ratio"], "exit_load": ["exit_load"],
    "min_sip": ["min_sip_investment"], "min_lumpsum": ["min_investment_amount"],
    "benchmark": ["benchmark_name"], "riskometer": ["risk"], "launch_date": ["launch_date"],
}


def clean_lines(text: str) -> str:
    out, prev = [], None
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if line and line != prev:
            out.append(line)
        prev = line
    return "\n".join(out)


def _find_in_json(obj: Any, keys: list[str]) -> Any:
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            for k in keys:
                v = cur.get(k)
                if isinstance(v, (str, int, float)) and str(v).strip():
                    return v
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)
    return None


def extract_facts(text: str, next_data: dict | None, fields: list[str]) -> dict[str, str]:
    facts: dict[str, str] = {}
    for field in fields:
        for pat in PATTERNS.get(field, []):
            m = re.search(pat, text, flags=re.IGNORECASE if field != "benchmark" else 0)
            if m:
                facts[field] = re.sub(r"\s+", " ", m.group(1)).strip()
                break
        if field not in facts and next_data and field in NEXT_KEYS:
            v = _find_in_json(next_data, NEXT_KEYS[field])
            if v is not None:
                facts[field] = f"{v}%" if field == "expense_ratio" and isinstance(v, (int, float)) else str(v)
    if "riskometer" in facts:
        facts["riskometer"] = facts["riskometer"].title() + " Risk"
    if "lock_in" in facts:
        m = re.match(r"(\d+)", facts["lock_in"])
        facts["lock_in"] = f"{m.group(1)} years" if m else facts["lock_in"]
    return facts


def load_html(html: str, src: dict, fetched_at: str) -> dict:
    cfg = get_config()
    soup = BeautifulSoup(html, "lxml")

    next_data = None
    nd = soup.find("script", id="__NEXT_DATA__")
    if nd and nd.string:
        try:
            next_data = json.loads(nd.string)
        except json.JSONDecodeError:
            next_data = None

    for tag in soup(["script"] + cfg["loading"]["drop_tags"]):
        tag.decompose()

    title_tag = soup.find("h1") or soup.find("title")
    title = re.sub(r"\s+", " ", title_tag.get_text(" ")).strip() if title_tag else src["scheme"]

    for h in soup.find_all(cfg["loading"]["heading_tags"]):
        h.insert_before(f"\n{H_MARK}")
        h.insert_after("\n")
    body = soup.body or soup
    text = clean_lines(body.get_text("\n"))

    # split into sections at heading markers
    sections: list[dict] = []
    for part in text.split(H_MARK):
        lines = [ln for ln in part.strip().splitlines() if ln.strip()]
        if not lines:
            continue
        heading, content = lines[0], "\n".join(lines[1:])
        sections.append({"heading": heading, "text": content})

    flat_text = text.replace(H_MARK, "")
    fields = SCHEME_FIELDS if src["doc_type"] == "scheme" else AMC_FIELDS
    facts = extract_facts(flat_text, next_data, fields)

    excl = [e.lower() for e in cfg["chunking"]["exclude_sections"]]
    kept = [s for s in sections if not any(e in s["heading"].lower() for e in excl)]

    return {
        "doc_id": src["id"], "url": src["url"], "doc_type": src["doc_type"], "title": title,
        "scheme": src["scheme"], "fetched_at": fetched_at, "facts": facts,
        "fact_labels": {k: LABELS[k] for k in facts},
        "sections": kept,
        "excluded_sections": [s["heading"] for s in sections if s not in kept],
        "char_count": len(flat_text),
    }


def main() -> list[dict]:
    cfg = get_config()
    raw_dir, out = path("raw"), path("loaded")
    out.mkdir(parents=True, exist_ok=True)
    manifest = {m["id"]: m for m in read_json(raw_dir / "manifest.json")}
    report, docs = [], []

    print("Phase 3 — loading raw HTML into structured documents")
    for src in cfg["sources"]:
        m = manifest.get(src["id"])
        if not m or m.get("status") != 200:
            print(f"  ✗ {src['id']:<16} skipped (not scraped)")
            report.append({"doc_id": src["id"], "status": "missing_raw"})
            continue
        html = (raw_dir / f"{src['id']}.html").read_text(encoding="utf-8", errors="replace")
        doc = load_html(html, src, m["fetched_at"])
        write_json(out / f"{src['id']}.json", doc)
        docs.append(doc)
        expected = SCHEME_FIELDS if src["doc_type"] == "scheme" else AMC_FIELDS
        missing = [f for f in expected if f not in doc["facts"] and f not in OPTIONAL_FIELDS]
        report.append({"doc_id": src["id"], "status": "ok", "facts_found": list(doc["facts"]),
                       "facts_missing": missing, "sections": len(doc["sections"]),
                       "excluded_sections": doc["excluded_sections"]})
        print(f"  ✓ {src['id']:<16} facts={len(doc['facts']):>2}  sections={len(doc['sections']):>2}"
              f"  missing={missing or '-'}")

    write_json(out / "load_report.json", report)
    print(f"  → {len(docs)} documents written to {out.relative_to(ROOT)}/ (load_report.json written)")
    return docs


if __name__ == "__main__":
    main()
