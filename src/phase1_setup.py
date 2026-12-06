"""Phase 1 — Creating the directory structure.

Run: python -m src.phase1_setup
"""
from __future__ import annotations

import shutil

from src.config import ROOT, get_config, path


def main() -> None:
    cfg = get_config()
    created = []
    for key in cfg["paths"]:
        p = path(key)
        if not p.exists():
            p.mkdir(parents=True, exist_ok=True)
            created.append(str(p.relative_to(ROOT)))
    (ROOT / "tests").mkdir(exist_ok=True)

    env_file, example = ROOT / ".env", ROOT / ".env.example"
    if not env_file.exists() and example.exists():
        shutil.copy(example, env_file)
        created.append(".env (copied from .env.example — add your API key)")

    print("Phase 1 — directory setup")
    for key in cfg["paths"]:
        print(f"  ✓ {cfg['paths'][key]}")
    print(f"  Created now: {created or 'nothing (already present)'}")


if __name__ == "__main__":
    main()
