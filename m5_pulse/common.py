"""Shared helpers for Milestone 5 stages."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.config import ROOT, get_config, read_json, write_json  # noqa: F401
from src.llm import LLMUnavailable, generate


def rc() -> dict:
    return get_config()["reviews"]


def pc() -> dict:
    return get_config()["pulse"]


def mc() -> dict:
    return get_config()["mcp"]


def rdir() -> Path:
    p = ROOT / rc()["dir"]
    p.mkdir(parents=True, exist_ok=True)
    return p


def out_dir() -> Path:
    p = ROOT / pc()["out_dir"]
    p.mkdir(parents=True, exist_ok=True)
    return p


def runs_dir() -> Path:
    p = ROOT / "runs"
    p.mkdir(parents=True, exist_ok=True)
    return p


def word_count(md: str) -> int:
    text = re.sub(r"[#>*_`|\-]+", " ", md)
    return len(re.findall(r"[A-Za-z0-9₹%][\w'’.,%₹/-]*", text))


def llm_json(system: str, user: str) -> Any:
    """Call the configured LLM and parse a JSON answer. Raises LLMUnavailable on any failure."""
    raw = generate(system, user)
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    m = re.search(r"(\{.*\}|\[.*\])", raw, flags=re.DOTALL)
    try:
        return json.loads(m.group(1) if m else raw)
    except (json.JSONDecodeError, AttributeError) as e:
        raise LLMUnavailable(f"LLM returned invalid JSON: {e}") from e


def is_synthetic(csv_path: str | Path) -> bool:
    return "synthetic" in str(csv_path).lower()
