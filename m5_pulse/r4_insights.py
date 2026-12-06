"""Stage R4 — rank themes, pick 3 verified quotes, detect the most common fee/charge confusion."""
from __future__ import annotations

import re

from m5_pulse.common import LLMUnavailable, llm_json, rc, rdir, write_json

FEE_SYSTEM = """You read app-store reviews of an investing app and find confusion about fees or charges.
Return JSON: {"issues": [{"fee_name": "<e.g. Exit load>", "confusion_summary": "<what users believe vs what they experienced, one neutral sentence>", "review_ids": ["..."]}]}
Only include reviews that clearly talk about a fee/charge/deduction. Use the review_id values given."""

# rule-based confusion summaries (used when no LLM is configured)
FEE_SUMMARIES = {
    "exit load": "Users report money being deducted when they redeem or withdraw mutual fund units and did not expect a charge at redemption.",
    "expense ratio": "Users are unsure why fund value is reduced by an ongoing charge they did not knowingly pay.",
    "stamp duty": "Users notice a small amount deducted from each purchase and do not know what it is.",
    "brokerage": "Users question brokerage charges shown on orders and how they are calculated.",
    "dp charges": "Users are surprised by depository (DP) charges deducted when selling.",
    "amc charges": "Users are unclear about annual maintenance charges on their account.",
    "gst": "Users question GST added on top of charges.",
}
REDEEM_CONTEXT = r"\b(redeem\w*|withdraw\w*|sell|sold|redemption)\b"
MF_CONTEXT = r"\b(mutual funds?|mf|sip|fund|units?|nav)\b"


def _has(text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(phrase)}\b", text, flags=re.IGNORECASE) is not None


def detect_fee_rules(reviews: list[dict]) -> dict:
    cfg = rc()
    explicit: dict[str, list[str]] = {f: [] for f in cfg["fee_keywords"]}
    inferred_exit: list[str] = []
    for r in reviews:
        t = r["review_text"]
        hit = False
        for fee, kws in cfg["fee_keywords"].items():
            if any(_has(t, k) for k in kws):
                explicit[fee].append(r["review_id"])
                hit = True
        if not hit and any(_has(t, w) for w in cfg["generic_fee_words"]) \
                and re.search(REDEEM_CONTEXT, t, re.I) and re.search(MF_CONTEXT, t, re.I):
            inferred_exit.append(r["review_id"])
    counts = {f: len(ids) for f, ids in explicit.items()}
    counts["exit load"] += len(inferred_exit)
    fee = max(counts, key=counts.get)
    ids = explicit[fee] + (inferred_exit if fee == "exit load" else [])
    return {"fee_name": "GST" if fee == "gst" else ("DP charges" if fee == "dp charges" else fee.capitalize()), "fee_key": fee,
            "confusion_summary": FEE_SUMMARIES.get(fee, ""), "supporting_review_ids": ids,
            "mention_count": len(ids), "explicit_mentions": len(explicit[fee]),
            "inferred_mentions": len(inferred_exit) if fee == "exit load" else 0,
            "all_counts": counts, "method": "rules"}


def detect_fee(reviews: list[dict]) -> dict:
    rules = detect_fee_rules(reviews)
    cfg = rc()
    cands = [r for r in reviews if any(_has(r["review_text"], w) for w in cfg["generic_fee_words"])
             or any(_has(r["review_text"], k) for kws in cfg["fee_keywords"].values() for k in kws)][:150]
    if not cands:
        return rules
    try:
        out = llm_json(FEE_SYSTEM, "\n".join(f"[{r['review_id']}] {r['review_text'][:400]}" for r in cands))
        valid = {r["review_id"] for r in cands}
        issues = []
        for it in out.get("issues", []):
            ids = [i for i in it.get("review_ids", []) if i in valid]
            if ids:
                issues.append({**it, "review_ids": list(dict.fromkeys(ids))})
        if not issues:
            return rules
        top = max(issues, key=lambda i: len(i["review_ids"]))
        return {"fee_name": str(top["fee_name"]).strip(), "fee_key": str(top["fee_name"]).strip().lower(),
                "confusion_summary": str(top.get("confusion_summary", "")).strip(),
                "supporting_review_ids": top["review_ids"], "mention_count": len(top["review_ids"]),
                "all_counts": {i["fee_name"]: len(i["review_ids"]) for i in issues}, "method": "llm",
                "rules_cross_check": {"fee_name": rules["fee_name"], "mention_count": rules["mention_count"]}}
    except LLMUnavailable:
        return rules


def pick_quotes(themes: list[dict], top_ids: list[int], reviews: list[dict], n: int) -> list[dict]:
    lo, hi = rc()["quote_words"]
    by_id = {r["review_id"]: r for r in reviews}
    chosen, used = [], set()
    rounds = 0
    while len(chosen) < n and rounds < 5:
        for tid in top_ids:
            if len(chosen) >= n:
                break
            th = next(t for t in themes if t["theme_id"] == tid)
            negative = th["neg_share"] >= 0.5
            for rid in th["member_ids_nearest"]:
                r = by_id[rid]
                wc = len(r["review_text"].split())
                if rid in used or not (lo <= wc <= hi) or "REDACTED" in r["review_text"]:
                    continue
                if negative and r["rating"] > 3 and rounds == 0:
                    continue
                used.add(rid)
                chosen.append({"review_id": rid, "text": r["review_text"], "rating": r["rating"],
                               "date": r["date"], "theme": th["name"]})
                break
        rounds += 1
    # verification: every quote must be an exact substring of a cleaned review
    for q in chosen:
        assert q["text"] in by_id[q["review_id"]]["review_text"], "quote not verbatim"
    return chosen


def _source_label(reviews: list[dict]) -> str:
    srcs = {r.get("source", "") for r in reviews}
    if srcs == {"play_store"}:
        return "Play Store reviews"
    if "synthetic" in srcs:
        return "SYNTHETIC test reviews"
    return "app reviews"


def run(reviews: list[dict], clusters: dict, stats: dict) -> dict:
    cfg = rc()
    themes = clusters["themes"]
    for t in themes:
        t["score"] = round(t["review_count"] * (1 + t["neg_share"]), 2)
    ranked = sorted(themes, key=lambda t: t["score"], reverse=True)
    top = ranked[: cfg["top_themes"]]
    quotes = pick_quotes(themes, [t["theme_id"] for t in top], reviews, cfg["quotes"])
    fee = detect_fee(reviews)
    fee["low_confidence"] = fee["mention_count"] < cfg["fee_min_mentions"]
    by_id = {r["review_id"]: r for r in reviews}
    fee["evidence"] = [{"review_id": i, "rating": by_id[i]["rating"], "text": by_id[i]["review_text"][:240]}
                       for i in fee["supporting_review_ids"][:5]]

    insights = {
        "product": "Groww – Mutual Funds",
        "source_csv": stats.get("source_csv"),
        "review_source": _source_label(reviews),
        "window": stats["window"],
        "total_reviews": len(reviews),
        "avg_rating": round(sum(r["rating"] for r in reviews) / len(reviews), 2),
        "themes": [{k: t[k] for k in ("theme_id", "name", "description", "review_count", "avg_rating", "neg_share",
                                      "score", "top_terms")} for t in ranked],
        "top_themes": [t["name"] for t in top],
        "quotes": quotes,
        "fee_issue": fee,
        "theme_naming": clusters["naming"],
    }
    write_json(rdir() / "04_insights.json", insights)
    return insights
