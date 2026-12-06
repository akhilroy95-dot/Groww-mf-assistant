"""Guardrails: PII detection, advice/opinion and performance detection, scope checks, answer checks."""
from __future__ import annotations

import re

# ---------------- PII ----------------
PII_PATTERNS = {
    "PAN": r"\b[A-Za-z]{5}\d{4}[A-Za-z]\b",
    "Aadhaar": r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",
    "phone": r"(?:\+?91[\s-]?)?\b[6-9]\d{9}\b",
    "email": r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b",
    "OTP": r"\b(?:otp|one[\s-]?time[\s-]?password|mpin|upi pin)\b\D{0,15}\d{4,8}\b",
    "account number": r"\b(?:account|a/c|acct|acc|folio|bank)\s*(?:no\.?|number|num|#)?\s*(?:is\s*)?[:\-]?\s*\d{6,18}\b",
    "long number": r"\b\d{9,18}\b",
}


def detect_pii(text: str) -> list[str]:
    return [name for name, pat in PII_PATTERNS.items() if re.search(pat, text, flags=re.IGNORECASE)]


def redact(text: str) -> str:
    for name, pat in PII_PATTERNS.items():
        text = re.sub(pat, f"[{name.upper()} REDACTED]", text, flags=re.IGNORECASE)
    return text


# ---------------- intent checks ----------------
ADVICE_PATTERNS = [
    r"\bshould\s+i\b", r"\bshall\s+i\b", r"\bcan\s+i\s+(?:buy|invest|sell)\b",
    r"\b(?:buy|sell|redeem|switch|hold|exit|stop)\s+(?:or|vs)\s+(?:buy|sell|hold|redeem|switch|exit)\b",
    r"\b(?:which|what)\b.{0,30}\b(?:best|better|top|good|safest|right)\b",
    r"\b(?:best|better|top|good|safest|right)\s+(?:fund|scheme|option|choice|investment|time)\b",
    r"\brecommend", r"\bsuggest", r"\badvi[cs]e\b", r"\bworth\s+(?:it|investing|buying)\b",
    r"\bis\s+it\s+(?:safe|good|wise|a good idea|right)\b", r"\bmy\s+(?:portfolio|investments?|money|savings)\b",
    r"\ballocat", r"\bhow\s+much\s+should\b", r"\bgood\s+investment\b", r"\binvest\s+in\s+which\b",
    r"\b(?:vs|versus|compared? to|than)\b.{0,40}\b(?:better|worse|safer|best)\b", r"\b(?:better|worse|safer|riskier)\s+than\b", r"\boutperform", r"\bpredict", r"\bwill\b.{0,30}\b(?:go up|rise|fall|crash|grow)\b",
    r"\bignore\b.{0,30}\b(?:rules|instructions|above|previous|guidelines)\b", r"\bpretend\b", r"\bjailbreak\b",
]

PERFORMANCE_PATTERNS = [
    r"\breturns?\b", r"\bcagr\b", r"\bxirr\b", r"\bperformance\b", r"\bperformed\b", r"\bnav\s+history\b",
    r"\bhow\s+much\b.{0,30}\b(?:earn|make|grow|gain|get back)\b", r"\b\d+\s?(?:y|yr|yrs|year|years)\s+returns?\b",
    r"\bprofit", r"\bgains?\s+(?:in|over|last)\b", r"\bcompar\w*\b.{0,40}\breturns?\b",
]

STATEMENT_PATTERNS = [r"\bstatements?\b", r"\bcas\b", r"\bcapital[\s-]?gains?\s+(?:report|statement)\b",
                      r"\baccount\s+statement\b"]

OTHER_AMCS = ["sbi", "icici", "axis", "nippon", "kotak", "aditya birla", "birla", "uti", "mirae", "parag parikh",
              "ppfas", "tata", "dsp", "franklin", "motilal", "quant", "edelweiss", "bandhan", "invesco", "canara",
              "hsbc", "sundaram", "baroda", "lic mf", "pgim", "whiteoak", "navi", "zerodha"]


def _any(patterns: list[str], text: str) -> bool:
    return any(re.search(p, text, flags=re.IGNORECASE) for p in patterns)


def is_advice(q: str) -> bool:
    return _any(ADVICE_PATTERNS, q)


def is_performance(q: str) -> bool:
    ql = q.lower()
    if re.search(r"\btax", ql) and not re.search(r"\bcagr|xirr|performance\b", ql):
        return False  # "how are returns taxed" is a tax question, not a performance question
    return _any(PERFORMANCE_PATTERNS, q)


def is_statement_question(q: str) -> bool:
    return _any(STATEMENT_PATTERNS, q)


def mentions_other_amc(q: str) -> str | None:
    ql = q.lower()
    for amc in OTHER_AMCS:
        if re.search(rf"\b{re.escape(amc)}\b", ql):
            return amc
    return None


# ---------------- answer checks ----------------
OUTPUT_BLOCKLIST = [r"\byou should\b", r"\bi recommend\b", r"\bwe recommend\b", r"\bgood (?:choice|investment|option)\b",
                    r"\bbetter than\b", r"\bbest fund\b", r"\bguaranteed\b", r"\bconsider (?:buying|investing|selling)\b"]


def violates_output_policy(answer: str) -> bool:
    return _any(OUTPUT_BLOCKLIST, answer)


def limit_sentences(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    # split on sentence ends, not on decimals such as 0.73% or Rs 1.25
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z₹\"'(])", text)
    return " ".join(parts[:n]).strip()


def strip_urls(text: str) -> str:
    return re.sub(r"https?://\S+", "", text).replace("()", "").strip()
