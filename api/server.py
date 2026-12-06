"""FastAPI backend — exposes the Phase 7 retriever as a JSON API.

Local:   uvicorn api.server:app --reload --port 8000
Vercel:  entrypoint set in pyproject.toml ([tool.vercel] entrypoint = "api.server:app")
         The static UI in public/ is served by Vercel's CDN at "/".
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from src.config import get_config, path, read_json  # noqa: E402
from src.llm import provider_info  # noqa: E402

app = FastAPI(title="Groww MF FAQ Assistant API", version="1.0.0")

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])

_retriever = None


def get_retriever():
    global _retriever
    if _retriever is None:
        from src.retriever import Retriever
        _retriever = Retriever()
    return _retriever


class AskRequest(BaseModel):
    question: str = Field(..., max_length=2000)
    debug: bool = False


@app.get("/api/health")
def health():
    try:
        n = get_retriever().col.count()
        return {"status": "ok", "chunks_in_db": n}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"vector DB not ready: {e}")


@app.get("/api/meta")
def meta():
    cfg = get_config()
    info = provider_info()
    vr = None
    try:
        vr = read_json(path("vectordb") / "verify_report.json")
    except Exception:
        pass
    return {
        "name": cfg["project"]["name"],
        "welcome": cfg["project"]["welcome"],
        "disclaimer": cfg["project"]["disclaimer"],
        "examples": cfg["examples"],
        "scope": [{"name": s["scheme"], "url": s["url"], "type": s["doc_type"]} for s in cfg["sources"]],
        "llm": {"provider": info["provider"], "model": info["model"], "configured": info["has_key"]},
        "embedding_model": cfg["embedding"]["model"],
        "vector_db": {"provider": "chromadb", "collection": cfg["vector_db"]["collection"],
                      "chunks": vr["vectors_in_db"] if vr else None},
    }


@app.post("/api/ask")
def ask(req: AskRequest):
    from src.retriever import log_query
    r = get_retriever()
    a = r.answer(req.question)
    log_query(req.question, a)
    out = a.to_dict()
    if req.debug:
        out["chunks"] = [{k: c[k] for k in ("chunk_id", "similarity", "score", "text")} for c in a.chunks]
    else:
        out.pop("chunks", None)
        out.pop("note", None)      # internal diagnostics only in debug mode
    return out


@app.get("/", include_in_schema=False)
def index():
    # On Vercel "/" is served from public/ by the CDN; this is for local uvicorn runs.
    return FileResponse(ROOT / "public" / "index.html")
