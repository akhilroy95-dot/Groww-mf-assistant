"""Downloads the ONNX export of sentence-transformers/all-MiniLM-L6-v2 (Xenova) into models/,
pinned to a revision and verified by SHA-256.

Run: python scripts/download_model.py
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
REV = "751bff37182d3f1213fa05d7196b954e230abad9"
BASE = f"https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/{REV}"
FILES = {
    "model.onnx": (f"{BASE}/onnx/model.onnx", "759c3cd2b7fe7e93933ad23c4c9181b7396442a2ed746ec7c1d46192c469c46e"),
    "tokenizer.json": (f"{BASE}/tokenizer.json", "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"),
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    out = ROOT / "models" / "all-MiniLM-L6-v2-onnx"
    out.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        target = out / name
        if target.exists() and sha256(target) == digest:
            print(f"  ✓ {name} already present")
            continue
        print(f"  ↓ {name}")
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(target, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        if sha256(target) != digest:
            target.unlink()
            sys.exit(f"checksum mismatch for {name}")
        print(f"  ✓ {name} verified")


if __name__ == "__main__":
    main()
