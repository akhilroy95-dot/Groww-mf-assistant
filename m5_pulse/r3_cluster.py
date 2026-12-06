"""Stage R3 — cluster review embeddings into ≤5 themes (k-means, k chosen by silhouette) and name them."""
from __future__ import annotations

import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from m5_pulse.common import LLMUnavailable, llm_json, rc, rdir, write_json

STOP = set("""a an the and or but if to of in on for with at by from is are was were be been am i me my we our you your it
its this that these those they them their he she his her not no yes so very just also too can could would should will do does
did done have has had get got go going app groww please pls plz all any more most some much many one even still than then
when what which who how why there here only after before again now new use using used like make made time times day days""".split())

# keyword sets → readable theme names (used when no LLM is configured)
THEME_LEXICON = {
    "Charges & deductions confusion": {"charge", "charged", "charges", "fee", "fees", "deducted", "deduction", "exit", "load",
                                       "brokerage", "hidden", "cut", "commission", "expense", "ratio", "stamp", "duty"},
    "Withdrawal & redemption delays": {"withdraw", "withdrawal", "redeem", "redemption", "credited", "bank", "account",
                                       "money", "stuck", "pending", "received", "transfer", "sell", "sold"},
    "SIP & order failures": {"sip", "mandate", "autopay", "failed", "order", "installment", "debit", "debited", "purchase", "nav"},
    "App bugs & login issues": {"login", "otp", "crash", "crashes", "bug", "bugs", "error", "slow", "update", "loading",
                                "hang", "glitch", "server", "down", "working", "open"},
    "Customer support experience": {"support", "customer", "care", "response", "ticket", "reply", "help", "chat", "call",
                                    "email", "executive", "complaint"},
    "Ease of use & trust (positive)": {"good", "easy", "best", "nice", "simple", "great", "excellent", "love", "smooth",
                                       "user", "friendly", "awesome", "helpful", "beginners", "interface"},
}

LABEL_SYSTEM = """You name clusters of app-store reviews for a product team.
Return JSON: {"name": "<2-4 word theme name>", "description": "<one neutral sentence describing the shared issue>"}.
Use only what the reviews say. No speculation."""


def _tokens(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", t.lower()) if w not in STOP and len(w) > 2]


def kmeans(x: np.ndarray, k: int, seed: int = 42, iters: int = 60) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    centers = [x[rng.integers(len(x))]]
    for _ in range(1, k):  # k-means++ init (cosine distance on normalised vectors)
        d = np.min(1 - x @ np.array(centers).T, axis=1).clip(min=0)
        p = d / d.sum() if d.sum() > 0 else None
        centers.append(x[rng.choice(len(x), p=p)])
    c = np.array(centers)
    labels = np.zeros(len(x), dtype=int)
    for _ in range(iters):
        new = np.argmax(x @ c.T, axis=1)
        if np.array_equal(new, labels) and _ > 0:
            break
        labels = new
        for j in range(k):
            m = x[labels == j]
            if len(m):
                v = m.mean(0)
                c[j] = v / (np.linalg.norm(v) or 1)
    return labels, c


def silhouette(x: np.ndarray, labels: np.ndarray) -> float:
    d = 1 - x @ x.T
    s = []
    for i in range(len(x)):
        same = labels == labels[i]
        if same.sum() <= 1:
            s.append(0.0)
            continue
        a = d[i, same].sum() / (same.sum() - 1)
        b = min(d[i, labels == j].mean() for j in set(labels) if j != labels[i])
        s.append((b - a) / max(a, b, 1e-9))
    return float(np.mean(s))


def _review_label(text: str) -> str | None:
    toks = set(_tokens(text)) | set(re.findall(r"[a-z]+", text.lower()))
    scores = {name: len(toks & lex) for name, lex in THEME_LEXICON.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def _fallback_name(reviews: list[dict], used: set[str]) -> tuple[str, str, list[str]]:
    """Majority vote of per-review keyword labels; a 'positive' name is never given to a mostly negative cluster."""
    toks = Counter(t for r in reviews for t in set(_tokens(r["review_text"])))
    top = [w for w, _ in toks.most_common(12)]
    neg_share = sum(r["rating"] <= 2 for r in reviews) / max(len(reviews), 1)
    votes = Counter(lab for r in reviews if (lab := _review_label(r["review_text"])))
    name = None
    for cand, cnt in votes.most_common():
        if cand in used or ("positive" in cand and neg_share > 0.4):
            continue
        if cnt >= 0.25 * len(reviews):
            name = cand
        break
    if name is None:
        name = " / ".join(w.title() for w in top[:3]) or "Other feedback"
    mix = ", ".join(f"{k.split(' (')[0].lower()} {round(100 * v / len(reviews))}%" for k, v in votes.most_common(3))
    desc = f"Mix: {mix}. Frequent words: {', '.join(top[:6])}."
    return name, desc, top


def run(reviews: list[dict], vecs: np.ndarray) -> dict:
    cfg = rc()
    n = len(reviews)
    kmax = min(cfg["max_themes"], max(1, n // 5))
    results = {}
    best_k, best_s, best = 1, -1.0, (np.zeros(n, dtype=int), vecs.mean(0, keepdims=True))
    for k in range(min(3, kmax), kmax + 1):
        labels, centers = kmeans(vecs, k)
        s = silhouette(vecs, labels) if k > 1 else 0.0
        results[k] = round(s, 4)
        if s > best_s:
            best_k, best_s, best = k, s, (labels, centers)
    labels, centers = best
    assert best_k <= cfg["max_themes"]

    themes, used, method = [], set(), "llm"
    groups = []
    for j in range(best_k):
        idx = np.where(labels == j)[0]
        order = idx[np.argsort(-(vecs[idx] @ centers[j]))]  # nearest to centroid first
        groups.append((idx, order, [reviews[i]["review_text"][:300] for i in order[:15]]))

    def _label(sample):
        try:
            out = llm_json(LABEL_SYSTEM, "REVIEWS:\n" + "\n".join(f"- {t}" for t in sample))
            return str(out["name"]).strip()[:40], str(out["description"]).strip()
        except (LLMUnavailable, KeyError, TypeError):
            return None

    with ThreadPoolExecutor(max_workers=best_k) as pool:      # all theme names in one round-trip
        llm_names = list(pool.map(_label, [g[2] for g in groups]))

    for j, ((idx, order, _), got) in enumerate(zip(groups, llm_names)):
        members = [reviews[i] for i in idx]
        if got:
            name, desc = got
            if name in used:
                name = f"{name} ({j + 1})"
        else:
            method = "keyword-fallback"
            name, desc, _ = _fallback_name(members, used)
        used.add(name)
        ratings = [r["rating"] for r in members]
        themes.append({
            "theme_id": j, "name": name, "description": desc, "review_count": len(members),
            "avg_rating": round(float(np.mean(ratings)), 2),
            "neg_share": round(sum(x <= 2 for x in ratings) / len(ratings), 3),
            "top_terms": [w for w, _ in Counter(t for r in members for t in set(_tokens(r["review_text"]))).most_common(8)],
            "member_ids_nearest": [reviews[i]["review_id"] for i in order],
        })
    out = {"k": best_k, "silhouette_by_k": results, "naming": method, "themes": themes}
    write_json(rdir() / "03_themes.json", {**out, "themes": [{k: v for k, v in t.items() if k != "member_ids_nearest"}
                                                           for t in themes]})
    with open(rdir() / "03_assignments.csv", "w", encoding="utf-8") as f:
        f.write("review_id,theme_id\n")
        for r, lab in zip(reviews, labels):
            f.write(f"{r['review_id']},{lab}\n")
    return out
