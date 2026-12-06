"""Fetch recent public Google Play reviews of the Groww app (used by the script and the Streamlit page)."""
from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from m5_pulse.common import ROOT, rc

FIELDS = ["review_id", "date", "rating", "review_text", "source", "app_version"]


def fetch_reviews(weeks: int | None = None, max_reviews: int | None = None, out: Path | None = None,
                  progress: Callable[[int], None] | None = None) -> Path:
    from google_play_scraper import Sort, reviews  # pip install google-play-scraper

    cfg = rc()
    weeks = weeks or cfg["window_weeks"]
    max_reviews = max_reviews or cfg["max_reviews"]
    cutoff = datetime.now(timezone.utc) - timedelta(weeks=weeks)
    rows, token = [], None
    while len(rows) < max_reviews:
        batch, token = reviews(cfg["app_id"], lang=cfg["lang"], country=cfg["country"],
                               sort=Sort.NEWEST, count=200, continuation_token=token)
        if not batch:
            break
        stop = False
        for r in batch:
            at = r["at"].replace(tzinfo=timezone.utc)
            if at < cutoff:
                stop = True
                break
            rows.append({"review_id": r["reviewId"], "date": at.strftime("%Y-%m-%d"), "rating": r["score"],
                         "review_text": (r.get("content") or "").replace("\n", " ").strip(),
                         "source": "play_store", "app_version": r.get("reviewCreatedVersion") or ""})
        if progress:
            progress(len(rows))
        if stop or token is None:
            break
    if not rows:
        raise RuntimeError("No reviews returned from Google Play")
    out = out or ROOT / cfg["raw_csv"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows[:max_reviews])
    return out
