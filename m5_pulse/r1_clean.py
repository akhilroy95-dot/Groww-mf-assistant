"""Stage R1 — load reviews CSV, filter to the date window, dedupe, drop short reviews, mask PII."""
from __future__ import annotations

import csv
import re
from datetime import date, timedelta
from pathlib import Path

from m5_pulse.common import ROOT, rc, rdir, write_json
from src.guardrails import redact

REQUIRED = ["review_id", "date", "rating", "review_text"]


def _norm(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def run(csv_path: str | Path | None = None, today: date | None = None, weeks: int | None = None,
        ratings: set[int] | None = None) -> dict:
    """weeks: override window_weeks (e.g. 4/8/12). ratings: keep only these star values (None = all)."""
    cfg = rc()
    weeks = weeks or cfg["window_weeks"]
    src = Path(csv_path) if csv_path else ROOT / cfg["raw_csv"]
    src = src if src.is_absolute() else ROOT / src
    if not src.exists():
        raise FileNotFoundError(f"{src} not found — run: python scripts/fetch_reviews.py")

    with open(src, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV is missing columns: {missing}")
        rows = list(reader)

    dates = sorted(r["date"][:10] for r in rows if r.get("date"))
    end = today or (date.fromisoformat(dates[-1]) if dates else date.today())
    start = end - timedelta(weeks=weeks)

    kept, seen = [], set()
    stats = {"input_rows": len(rows), "out_of_window": 0, "rating_filtered": 0, "empty_or_short": 0,
             "duplicates": 0, "pii_masked": 0, "weeks": weeks, "ratings": sorted(ratings) if ratings else "all"}
    for r in rows:
        try:
            d = date.fromisoformat(r["date"][:10])
            rating = int(float(r["rating"]))
        except (ValueError, TypeError):
            stats["empty_or_short"] += 1
            continue
        if not (start <= d <= end):
            stats["out_of_window"] += 1
            continue
        if ratings and rating not in ratings:
            stats["rating_filtered"] += 1
            continue
        text = re.sub(r"\s+", " ", r.get("review_text") or "").strip()
        if len(text.split()) < cfg["min_words"]:
            stats["empty_or_short"] += 1
            continue
        key = _norm(text)
        if key in seen:
            stats["duplicates"] += 1
            continue
        seen.add(key)
        masked = redact(text)
        stats["pii_masked"] += masked != text
        kept.append({"review_id": r["review_id"], "date": d.isoformat(), "rating": rating, "review_text": masked,
                     "source": r.get("source", ""), "app_version": r.get("app_version", "")})

    cap = cfg.get("max_analyse")
    if cap and len(kept) > cap:
        kept = sorted(kept, key=lambda r: r["date"], reverse=True)[:cap]
        stats["capped_to_newest"] = cap
    out = rdir() / "01_clean.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["review_id", "date", "rating", "review_text", "source", "app_version"])
        w.writeheader()
        w.writerows(kept)
    stats.update(kept=len(kept), window={"start": start.isoformat(), "end": end.isoformat()},
                 source_csv=str(src.relative_to(ROOT) if src.is_relative_to(ROOT) else src))
    write_json(rdir() / "01_clean_stats.json", stats)
    if not kept:
        raise ValueError("No reviews left after cleaning — check the CSV dates and window_weeks")
    return {"reviews": kept, "stats": stats}


def load_clean() -> list[dict]:
    with open(rdir() / "01_clean.csv", encoding="utf-8") as f:
        return [{**r, "rating": int(r["rating"])} for r in csv.DictReader(f)]
