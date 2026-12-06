"""Fetch recent public Google Play reviews of the Groww app into data/reviews/00_raw.csv.

Run on your PC (needs internet):  python scripts/fetch_reviews.py
Options:                          --weeks 12   --max 3000
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import get_config  # noqa: E402


def main() -> None:
    rc = get_config()["reviews"]
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=rc["window_weeks"])
    ap.add_argument("--max", type=int, default=rc["max_reviews"])
    a = ap.parse_args()

    try:
        from google_play_scraper import Sort, reviews
    except ImportError:
        sys.exit("Install the scraper first:  pip install google-play-scraper")

    cutoff = datetime.now(timezone.utc) - timedelta(weeks=a.weeks)
    rows, token = [], None
    print(f"Fetching Google Play reviews for {rc['app_id']} (last {a.weeks} weeks, max {a.max})…")
    while len(rows) < a.max:
        batch, token = reviews(rc["app_id"], lang=rc["lang"], country=rc["country"],
                               sort=Sort.NEWEST, count=200, continuation_token=token)
        if not batch:
            break
        stop = False
        for r in batch:
            at = r["at"].replace(tzinfo=timezone.utc)
            if at < cutoff:
                stop = True
                break
            rows.append({
                "review_id": r["reviewId"],
                "date": at.strftime("%Y-%m-%d"),
                "rating": r["score"],
                "review_text": (r.get("content") or "").replace("\n", " ").strip(),
                "source": "play_store",
                "app_version": r.get("reviewCreatedVersion") or "",
            })
        print(f"  {len(rows)} reviews so far…")
        if stop or token is None:
            break

    out = ROOT / rc["raw_csv"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["review_id", "date", "rating", "review_text", "source", "app_version"])
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} reviews → {out.relative_to(ROOT)}")
    print("Note: reviewer names are not saved. Review text is PII-masked later in stage R1.")


if __name__ == "__main__":
    main()
