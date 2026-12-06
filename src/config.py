"""Loads config.yaml + .env. Every phase imports settings from here."""
from __future__ import annotations

import json
import os
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.getenv("APP_CONFIG", ROOT / "config.yaml"))


@lru_cache(maxsize=1)
def get_config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env", override=False)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    _validate(cfg)
    return cfg


def _validate(cfg: dict) -> None:
    for key in ("paths", "sources", "chunking", "embedding", "vector_db", "retrieval", "llm", "guardrails"):
        if key not in cfg:
            raise ValueError(f"config.yaml is missing the '{key}' section")
    ids = [s["id"] for s in cfg["sources"]]
    if len(ids) != len(set(ids)):
        raise ValueError("config.yaml: source ids must be unique")
    if cfg["scraping"].get("follow_links"):
        raise ValueError("config.yaml: follow_links must stay false (only listed pages are scraped)")


RUNTIME_TMP = Path(os.getenv("RUNTIME_TMP", "/tmp/groww-mf"))
WRITABLE_KEYS = {"vectordb", "logs"}


def on_serverless() -> bool:
    """Vercel (and similar) give a read-only filesystem except /tmp."""
    return bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))


def path(name: str) -> Path:
    """Absolute path for a key in config.paths (writable copies under /tmp on serverless)."""
    p = ROOT / get_config()["paths"][name]
    if on_serverless() and name in WRITABLE_KEYS:
        tmp = RUNTIME_TMP / p.name
        if not tmp.exists():
            if p.exists():
                shutil.copytree(p, tmp)
            else:
                tmp.mkdir(parents=True, exist_ok=True)
        return tmp
    return p


def env(name: str, default: str | None = None) -> str | None:
    get_config()  # ensures .env is loaded
    val = os.getenv(name, default)
    return val.strip() if isinstance(val, str) else val


def write_json(p: Path, data: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))
