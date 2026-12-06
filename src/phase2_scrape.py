"""Phase 2 — Scraping documents.

Fetches ONLY the URLs listed in config.yaml -> sources and saves the raw HTML as received.
Links inside these pages are never followed (no crawling).

Run:  python -m src.phase2_scrape
      python -m src.phase2_scrape --offline tests/fixtures/html   # use saved HTML snapshots instead
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from src.config import ROOT, get_config, path, write_json


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def _host_allowed(url: str, allowed: list[str]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in allowed)


def fetch(url: str, sc: dict) -> requests.Response:
    headers = {
        "User-Agent": sc["user_agent"],
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-IN,en;q=0.9",
    }
    last_err: Exception | None = None
    for attempt in range(1, sc["retries"] + 1):
        try:
            resp = requests.get(url, headers=headers, timeout=sc["timeout_s"], allow_redirects=True)
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:  # retry with backoff
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"failed after {sc['retries']} attempts: {last_err}")


def main(offline_dir: str | None = None) -> list[dict]:
    cfg = get_config()
    sc = cfg["scraping"]
    out = path("raw")
    out.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    print(f"Phase 2 — scraping {len(cfg['sources'])} pages (follow_links={sc['follow_links']})")
    for i, src in enumerate(cfg["sources"]):
        rec = {"id": src["id"], "url": src["url"], "doc_type": src["doc_type"],
               "mode": "offline_snapshot" if offline_dir else "live"}
        target = out / f"{src['id']}.html"
        try:
            if not _host_allowed(src["url"], sc["allowed_domains"]):
                raise ValueError(f"host not in allowed_domains {sc['allowed_domains']}")

            if offline_dir:
                snap = Path(offline_dir)
                snap = snap if snap.is_absolute() else ROOT / snap
                shutil.copy(snap / f"{src['id']}.html", target)
                body = target.read_bytes()
                rec.update(final_url=src["url"], status=200)
            else:
                if i:
                    time.sleep(sc["delay_s"])
                resp = fetch(src["url"], sc)
                if not _host_allowed(resp.url, sc["allowed_domains"]):
                    raise ValueError(f"redirected outside allowed domains: {resp.url}")
                body = resp.content
                target.write_bytes(body)
                rec.update(final_url=resp.url, status=resp.status_code)

            rec.update(file=_rel(target), bytes=len(body),
                       sha256=hashlib.sha256(body).hexdigest(),
                       fetched_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
            print(f"  ✓ {src['id']:<16} {rec['bytes']:>9,} bytes  ({rec['mode']})")
        except Exception as e:  # record and continue with the next page
            rec.update(status="error", error=str(e))
            print(f"  ✗ {src['id']:<16} ERROR: {e}")
        manifest.append(rec)

    write_json(out / "manifest.json", manifest)
    ok = sum(1 for r in manifest if r["status"] == 200)
    print(f"  → {ok}/{len(manifest)} pages saved to {_rel(out)}/ (manifest.json written)")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", help="folder with <id>.html snapshots to use instead of live fetch")
    main(ap.parse_args().offline)
