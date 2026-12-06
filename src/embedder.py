"""Shared embedder — the SAME instance/config is used for ingestion (phase 5) and retrieval (phase 7).

Backends (config.embedding.backend):
  sentence_transformers : SentenceTransformer(model).encode(normalize_embeddings=True)   [default]
  onnx                  : ONNX export of the same model via onnxruntime + tokenizers,
                          mean pooling + L2 normalisation (same maths as the ST model)
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np

from src.config import ROOT, get_config


class Embedder:
    def __init__(self) -> None:
        ec = get_config()["embedding"]
        self.model_name = ec["model"]
        self.backend = os.getenv("EMBEDDING_BACKEND", ec["backend"])  # env override, e.g. for offline runs
        self.batch_size = ec["batch_size"]
        self.normalize = ec["normalize"]
        if self.backend == "sentence_transformers":
            from sentence_transformers import SentenceTransformer
            self._st = SentenceTransformer(self.model_name, device="cpu")
        elif self.backend == "onnx":
            import onnxruntime as ort
            from tokenizers import Tokenizer
            d = ROOT / ec["onnx_model_dir"]
            self._tok = Tokenizer.from_file(str(d / "tokenizer.json"))
            self._tok.enable_truncation(max_length=256)  # all-MiniLM-L6-v2 max_seq_length
            self._tok.enable_padding(pad_id=0, pad_token="[PAD]")
            so = ort.SessionOptions()
            so.enable_cpu_mem_arena = False      # don't keep a growing memory pool (free tier has ~1 GB)
            so.enable_mem_pattern = False
            so.intra_op_num_threads = 2
            so.inter_op_num_threads = 1
            self._sess = ort.InferenceSession(str(d / "model.onnx"), sess_options=so, providers=["CPUExecutionProvider"])
            self._inputs = {i.name for i in self._sess.get_inputs()}
        else:
            raise ValueError(f"unknown embedding backend: {self.backend}")

    def encode(self, texts: list[str]) -> np.ndarray:
        if self.backend == "sentence_transformers":
            vecs = self._st.encode(texts, batch_size=self.batch_size,
                                   normalize_embeddings=self.normalize, show_progress_bar=False)
            return np.asarray(vecs, dtype=np.float32)
        out = []
        for i in range(0, len(texts), self.batch_size):
            enc = self._tok.encode_batch(texts[i:i + self.batch_size])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = np.zeros_like(ids)
            hidden = self._sess.run(None, feed)[0]                       # (b, seq, 384)
            m = mask[..., None].astype(np.float32)
            pooled = (hidden * m).sum(1) / np.clip(m.sum(1), 1e-9, None)  # mean pooling
            if self.normalize:
                pooled /= np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12, None)
            out.append(pooled.astype(np.float32))
        return np.vstack(out) if out else np.zeros((0, get_config()["embedding"]["dim"]), np.float32)


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    return Embedder()
