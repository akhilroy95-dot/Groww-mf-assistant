"""Fetch recent public Google Play reviews of the Groww app into data/reviews/00_raw.csv.

Run (needs internet):  python scripts/fetch_reviews.py   [--weeks 12] [--max 3000]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from m5_pulse.common import rc  # noqa: E402
from m5_pulse.fetch import fetch_reviews  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=int, default=rc()["window_weeks"])
    ap.add_argument("--max", type=int, default=rc()["max_reviews"])
    a = ap.parse_args()
    print(f"Fetching Google Play reviews for {rc()['app_id']} (last {a.weeks} weeks, max {a.max})…")
    out = fetch_reviews(a.weeks, a.max, progress=lambda n: print(f"  {n} reviews so far…"))
    print(f"Saved → {out.relative_to(ROOT)}  (reviewer names are not saved; text is PII-masked in stage R1)")


if __name__ == "__main__":
    main()
