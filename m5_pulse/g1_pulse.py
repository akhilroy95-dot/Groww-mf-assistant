"""Stage G1 — Weekly Product Pulse (≤250 words): top themes, quotes, key observation, 3 action ideas."""
from __future__ import annotations

import json
import re
from datetime import date

from m5_pulse.common import LLMUnavailable, generate, out_dir, pc, word_count

HEADINGS = ["## Top themes", "## What users say", "## Key observation", "## Action ideas"]

SYSTEM = f"""You write a weekly internal product pulse for the Groww mutual-funds product team.
Use ONLY the INSIGHTS JSON. Output Markdown with exactly these headings in order:
{chr(10).join(HEADINGS)}
Rules: at most 230 words in total; under "What users say" copy the 3 quotes EXACTLY as given, each as a '> ' blockquote;
"Key observation" = 2 sentences on what is going wrong / trending (mention the fee confusion);
"Action ideas" = exactly 3 numbered, concrete product actions. No return/performance figures. No invented numbers."""

ACTION_BANK = {
    "fee": "Show the {fee} amount and rule on the redeem/sell confirmation screen before the user confirms.",
    "fee2": "Add an in-app '{fee} explained' tooltip on scheme pages, reusing the support snippet from this pulse.",
    "withdraw": "Add a redemption tracker with expected credit date (T+n) and push updates until money reaches the bank.",
    "sip": "Alert users before an SIP installment when the autopay mandate is inactive, with a one-tap fix.",
    "bug": "Prioritise crash/OTP login fixes from the latest release; add a status banner during incidents.",
    "support": "Route fee and redemption tickets to a human agent within 24h and publish the FAQ answer in chat.",
}


def _action_keys(insights: dict) -> list[str]:
    names = " ".join(insights["top_themes"]).lower()
    keys = ["fee"]
    for k, words in [("withdraw", "withdraw redemption"), ("sip", "sip order"), ("bug", "bug login crash"),
                     ("support", "support")]:
        if any(w in names for w in words.split()):
            keys.append(k)
    keys.append("fee2")
    return list(dict.fromkeys(keys))[:3]


def template_pulse(insights: dict, week: str) -> str:
    fee = insights["fee_issue"]
    fee_name = fee["fee_name"]
    themes = {t["name"]: t for t in insights["themes"]}
    lines = [f"# Weekly Product Pulse — Groww Mutual Funds (week ending {week})",
             f"*{insights['total_reviews']} {insights.get('review_source', 'app reviews')}, {insights['window']['start']} to {insights['window']['end']} · "
             f"avg rating {insights['avg_rating']}*", "", HEADINGS[0]]
    for i, name in enumerate(insights["top_themes"], 1):
        t = themes[name]
        lines.append(f"{i}. **{name}** — {t['review_count']} reviews, {round(t['neg_share'] * 100)}% negative.")
    lines += ["", HEADINGS[1]]
    for q in insights["quotes"]:
        lines.append(f"> \"{q['text']}\" — {q['rating']}★, {q['theme']}")
        lines.append("")
    lines += [HEADINGS[2],
              f"{fee['mention_count']} reviews describe money deducted on redemption or other charges they did not expect; "
              f"this maps to **{fee_name}**. Fee confusion overlaps with the top complaint theme and drags ratings down."
              if fee["mention_count"] else "No recurring fee confusion detected this week.",
              "", HEADINGS[3]]
    for i, k in enumerate(_action_keys(insights), 1):
        lines.append(f"{i}. {ACTION_BANK[k].format(fee=fee_name.lower())}")
    return "\n".join(lines)


def validate(md: str, insights: dict) -> list[str]:
    errs = []
    if word_count(md) > pc()["max_words"]:
        errs.append(f"too long ({word_count(md)} words)")
    pos = [md.find(h) for h in HEADINGS]
    if -1 in pos or pos != sorted(pos):
        errs.append("missing or out-of-order headings")
    for q in insights["quotes"]:
        if q["text"] not in md:
            errs.append(f"quote {q['review_id']} not verbatim")
    actions = re.findall(r"^\s*\d+\.\s", md.split(HEADINGS[3])[-1], flags=re.MULTILINE) if HEADINGS[3] in md else []
    if len(actions) != pc()["actions"]:
        errs.append(f"{len(actions)} actions (need {pc()['actions']})")
    return errs


def run(insights: dict, week: str | None = None) -> dict:
    week = week or date.today().isoformat()
    method, note = "template", ""
    md = None
    slim = {k: insights[k] for k in ("total_reviews", "window", "avg_rating", "top_themes", "quotes")}
    slim["themes"] = [{k: t[k] for k in ("name", "description", "review_count", "neg_share")} for t in insights["themes"]]
    slim["fee_issue"] = {k: insights["fee_issue"].get(k) for k in ("fee_name", "confusion_summary", "mention_count")}
    try:
        body = generate(SYSTEM, "INSIGHTS:\n" + json.dumps(slim, ensure_ascii=False))
        header = (f"# Weekly Product Pulse — Groww Mutual Funds (week ending {week})\n"
                  f"*{insights['total_reviews']} {insights.get('review_source', 'app reviews')}, {insights['window']['start']} to "
                  f"{insights['window']['end']} · avg rating {insights['avg_rating']}*\n\n")
        md = header + body.strip()
        errs = validate(md, insights)
        if errs:
            note, md = f"LLM draft rejected ({'; '.join(errs)}); used template.", None
        else:
            method = "llm"
    except LLMUnavailable as e:
        note = f"LLM unavailable ({e}); used template."
    if md is None:
        md = template_pulse(insights, week)
    errs = validate(md, insights)
    path = out_dir() / f"weekly_pulse_{week}.md"
    path.write_text(md + "\n", encoding="utf-8")
    return {"markdown": md, "path": str(path), "word_count": word_count(md), "method": method, "note": note,
            "validation_errors": errs}
