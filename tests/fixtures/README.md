# Offline HTML snapshots (test fixtures)

`html/<id>.html` are **reconstructed snapshots** of the 5 Groww pages, built by `make_fixtures.py`
from the facts read from the live pages on 2026-12-06 (expense ratio, exit load, min SIP, lock-in,
riskometer, benchmark, fund size, managers, stamp duty, tax text, AMC key information).

They exist so the pipeline and tests can run where groww.in is unreachable:

    python run_pipeline.py --offline tests/fixtures/html

They are **not** the real page HTML. For the real corpus run `python run_pipeline.py` (live scrape).
Facts change over time; re-scrape before a demo.
