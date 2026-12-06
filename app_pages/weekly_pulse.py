"""Milestone 5 page — Groww Review Pulse: a 4-step flow
   01 Load  →  02 Insights  →  03 Pulse  →  04 Approve (MCP: append_to_doc + create_email_draft)
All numbers come from the real pipeline (m5_pulse); charts are inline SVG so the page needs no chart library."""
from __future__ import annotations

import csv
import html
import json
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_config  # noqa: E402
from src.llm import provider_info  # noqa: E402

cfg = get_config()
REAL_CSV = ROOT / cfg["reviews"]["raw_csv"]
SYN_CSV = ROOT / "tests/fixtures/reviews_synthetic_test.csv"
PALETTE = ["#5EE0A0", "#8B7CF6", "#6CC7F7", "#F2B65A", "#EE6E7E"]
RATING_OPTS = {"All ratings": None, "1–2 ★": {1, 2}, "3 ★": {3}, "4–5 ★": {4, 5}}
WEEK_OPTS = {4: "Last month", 8: "Two months", 12: "Full window"}
e = html.escape

# ------------------------------------------------------------------ styles
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500&display=swap');
:root{--g:#5EE0A0;--b:#6CC7F7;--p:#8B7CF6;--o:#F2B65A;--r:#EE6E7E;--ink:#EEF2F7;--mut:rgba(226,232,240,.62);--line:rgba(255,255,255,.12)}
.stApp{background:
  linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px) 0 0/72px 72px,
  linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px) 0 0/72px 72px,
  radial-gradient(1100px 700px at 0% 0%,#2e7a5f 0%,transparent 60%),
  radial-gradient(900px 800px at 100% 70%,#3a3f9c 0%,transparent 60%),
  linear-gradient(165deg,#163a33 0%,#1d4b5c 38%,#2b3b7c 72%,#10162a 100%);
  background-attachment:fixed;color:var(--ink);font-family:Inter,system-ui,sans-serif}
header[data-testid="stHeader"]{background:rgba(10,24,24,.55);backdrop-filter:blur(10px)}
#MainMenu,footer,[data-testid="stToolbar"]{visibility:hidden}
.block-container{max-width:860px;padding-top:4.2rem;padding-bottom:5rem}
h1,h2,h3,.hl,.disp{font-family:Manrope,Inter,sans-serif}
p,li,label,span{color:var(--ink)}
/* top bar */
.topbar{display:flex;align-items:center;justify-content:space-between;padding:14px 4px 26px}
.brand{display:flex;align-items:center;gap:12px;font:800 1.25rem Manrope,Inter,system-ui,sans-serif}
.logo{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(135deg,var(--g),var(--b) 55%,var(--p))}
.steps{display:flex;align-items:center;gap:6px}
.dot{width:34px;height:34px;border-radius:50%;display:grid;place-items:center;font:600 .9rem Inter,system-ui,sans-serif;border:1.5px solid rgba(255,255,255,.28);color:rgba(255,255,255,.7)}
.dot.on{background:var(--g);color:#0b2a1f;border-color:var(--g);box-shadow:0 0 0 5px rgba(94,224,160,.18),0 0 22px rgba(94,224,160,.45)}
.dot.done{border-color:var(--g);color:var(--g)}
.dash{width:10px;height:2px;background:rgba(255,255,255,.25);border-radius:2px}.dash.done{background:var(--b)}
/* headings */
.eyebrow{display:flex;align-items:center;gap:12px;color:var(--g);font:700 .82rem Inter,system-ui,sans-serif;letter-spacing:.22em;text-transform:uppercase;margin:6px 0 10px}
.eyebrow:before{content:"";width:26px;height:2px;background:var(--g);border-radius:2px}
.hl{font-size:clamp(2.1rem,5.4vw,3.2rem);font-weight:800;line-height:1.05;letter-spacing:-.03em;margin:0 0 14px;color:var(--ink)}
.hl em{font-style:normal;background:linear-gradient(90deg,var(--g),var(--b) 55%,var(--p));-webkit-background-clip:text;background-clip:text;color:transparent}
.sub{color:var(--mut);font-size:1.12rem;line-height:1.55;margin-bottom:22px}
/* glass cards */
.gcard,div[class*="st-key-g_"]{background:linear-gradient(160deg,rgba(255,255,255,.10),rgba(255,255,255,.04));border:1px solid var(--line);border-radius:26px;padding:26px 26px 22px;margin:0 0 18px;backdrop-filter:blur(14px);box-shadow:0 10px 40px rgba(0,0,0,.18)}
div[class*="st-key-g_"][class*="_on"]{border:1.5px solid rgba(94,224,160,.75);box-shadow:0 0 0 4px rgba(94,224,160,.08),0 10px 40px rgba(0,0,0,.2)}
.ctitle{font:800 1.35rem Manrope,Inter,system-ui,sans-serif;margin:0 0 4px;color:var(--ink)}.cmut{color:var(--mut);font-size:.98rem;margin:0 0 18px}
.lbl{color:rgba(226,232,240,.5);font:700 .8rem Inter,system-ui,sans-serif;letter-spacing:.2em;text-transform:uppercase;margin:4px 0 10px}
.ico{width:58px;height:58px;border-radius:16px;display:grid;place-items:center;font-size:1.5rem;margin-bottom:16px}
.ico.grad{background:linear-gradient(135deg,var(--g),var(--b) 55%,var(--p))}.ico.flat{background:rgba(255,255,255,.08)}
.ico.gr{background:rgba(94,224,160,.16);color:var(--g)}.ico.pu{background:rgba(139,124,246,.18);color:var(--p)}
.check{float:right;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:1.5px solid rgba(255,255,255,.3)}
.check.on{background:var(--g);border-color:var(--g);color:#0b2a1f;font-weight:800}
.chips{display:flex;flex-wrap:wrap;gap:10px;margin:6px 0 14px}
.chip{padding:9px 16px;border-radius:14px;border:1px solid var(--line);background:rgba(255,255,255,.06);font:500 .95rem Inter,system-ui,sans-serif;color:var(--ink)}
.chip.good{color:var(--g);border-color:rgba(94,224,160,.5);background:rgba(94,224,160,.08)}
.chip.bad{color:var(--r);border-color:rgba(238,110,126,.5);background:rgba(238,110,126,.08)}
/* stats */
.sgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:18px}
.stat{background:linear-gradient(160deg,rgba(255,255,255,.10),rgba(255,255,255,.04));border:1px solid var(--line);border-radius:24px;padding:22px}
.big{font:800 2.5rem Manrope,Inter,system-ui,sans-serif;letter-spacing:-.03em;line-height:1;display:flex;align-items:center;gap:12px}
.slab{color:var(--mut);margin-top:10px;font-size:.98rem}
/* theme legend, bars */
.trow{display:grid;grid-template-columns:18px 1fr auto;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid rgba(255,255,255,.06)}
.sw{width:16px;height:16px;border-radius:5px}.rank{display:inline-block;margin-left:8px;padding:2px 8px;border-radius:8px;background:rgba(255,255,255,.12);font:700 .78rem Inter,system-ui,sans-serif}
.mono{font-family:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,monospace;font-size:.92rem;color:rgba(226,232,240,.8)}
.rt{padding:4px 9px;border-radius:9px;background:rgba(255,255,255,.07);margin-left:6px}
.brow{display:grid;grid-template-columns:38px 1fr 56px;gap:14px;align-items:center;margin:10px 0}
.track{height:12px;border-radius:8px;background:rgba(255,255,255,.08);overflow:hidden}.fill{height:100%;border-radius:8px}
/* quotes */
.qmark{font:800 3.4rem Manrope,Inter,system-ui,sans-serif;line-height:.6;height:30px}
.qtext{font-size:1.12rem;line-height:1.6;margin:14px 0 18px;color:var(--ink)}
.qfoot{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.tag{padding:6px 14px;border-radius:12px;font:600 .9rem Inter,system-ui,sans-serif}
/* pulse markdown card */
div[class*="st-key-g_md"] h1{font:800 1.9rem Manrope,Inter,system-ui,sans-serif;letter-spacing:-.02em;margin:.2rem 0 .4rem;color:var(--ink)}
div[class*="st-key-g_md"] h2{font:700 .85rem Inter,system-ui,sans-serif!important;letter-spacing:.2em;text-transform:uppercase;color:var(--g)!important;margin:1.4rem 0 .5rem}
div[class*="st-key-g_md"] blockquote{border-left:3px solid var(--p);background:rgba(255,255,255,.06);border-radius:0 16px 16px 0;padding:10px 16px;margin:10px 0}
div[class*="st-key-g_md"] p,div[class*="st-key-g_md"] li{color:rgba(238,242,247,.88);font-size:1.02rem}
div[class*="st-key-g_md"] a{color:var(--b)}
div[class*="st-key-g_md"] em{color:var(--mut)}
.ring{display:flex;align-items:center;gap:12px;float:right;color:var(--mut);font-size:.9rem}
/* widgets */
.stButton>button,.stDownloadButton>button{border-radius:16px;border:1px solid var(--line);background:rgba(255,255,255,.07);color:var(--ink);font:600 1rem Inter,system-ui,sans-serif;min-height:3rem}
.stButton>button:hover{border-color:var(--g);color:var(--g)}
[data-testid="stBaseButton-primary"]{background:linear-gradient(90deg,var(--g),var(--b) 70%,#7aa8f8)!important;color:#0b1f2a!important;border:0!important;font:700 1.12rem Inter,system-ui,sans-serif!important;min-height:3.6rem;box-shadow:0 10px 30px rgba(108,199,247,.25)}
[data-testid="stBaseButton-primary"] p{color:#0b1f2a!important;font-weight:700}
[data-testid="stBaseButton-tertiary"] p{color:var(--mut)!important}
.st-key-weeks_ctl button,.st-key-rating_ctl button{background:rgba(255,255,255,.05)!important;border:1px solid var(--line)!important;border-radius:14px!important;min-height:2.9rem;padding:0 16px!important}
.st-key-weeks_ctl button p,.st-key-rating_ctl button p{color:rgba(238,242,247,.82)!important;font-weight:500}
.st-key-weeks_ctl button[aria-checked="true"]{background:linear-gradient(135deg,var(--g),var(--b) 60%,var(--p))!important;border:0!important;box-shadow:0 8px 24px rgba(108,199,247,.25)}
.st-key-rating_ctl button[aria-checked="true"]{background:#EEF2F7!important;border:0!important}
.st-key-weeks_ctl button[aria-checked="true"] p,.st-key-rating_ctl button[aria-checked="true"] p{color:#0b1f2a!important;font-weight:700}
[data-testid="stAlert"]{background:rgba(242,182,90,.12)!important;border:1px solid rgba(242,182,90,.45);border-radius:16px}
[data-testid="stAlert"] p{color:#F6CF8E!important}
[data-testid="stBaseButton-tertiary"]{background:transparent!important;border:0!important;min-height:auto!important}
[data-testid="stTextInput"] input{background:rgba(0,0,0,.25);border-radius:14px;color:var(--ink);min-height:3rem}
[data-testid="stFileUploaderDropzone"]{background:rgba(0,0,0,.18);border-radius:16px}
[data-testid="stExpander"] details,[data-testid="stStatusWidget"],div[data-testid="stExpander"]{background:rgba(255,255,255,.05);border:1px solid var(--line);border-radius:18px}
.foot{color:rgba(226,232,240,.45);font-size:.85rem;text-align:center;margin-top:36px}
@media(max-width:640px){.sgrid{grid-template-columns:1fr 1fr}.big{font-size:2rem}.topbar{flex-wrap:wrap;gap:12px}}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ helpers
def md(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def nice(d: str) -> str:
    x = date.fromisoformat(d)
    return f"{x.day} {x.strftime('%b %Y')}"


def icon(name: str, color: str = "#0b1f2a") -> str:
    paths = {
        "search": '<path d="M4 6h12M4 11h8M4 16h6"/><circle cx="17" cy="15" r="3"/><path d="M19.5 17.5 22 20"/>',
        "upload": '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M5 20h14"/>',
        "doc": '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
        "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    }
    return (f'<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round">{paths[name]}</svg>')


def topbar(step: int) -> None:
    parts = []
    for i in range(1, 5):
        cls = "on" if i == step else ("done" if i < step else "")
        parts.append(f'<div class="dot {cls}">{"✓" if i < step else i}</div>')
        if i < 4:
            parts.append(f'<div class="dash {"done" if i < step else ""}"></div>')
    md('<div class="topbar"><div class="brand"><div class="logo"><svg width="22" height="22" viewBox="0 0 24 24" '
       'fill="none" stroke="#0b1f2a" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
       '<path d="M3 12h4l3-8 4 16 3-8h4"/></svg></div>Review Pulse</div>'
       f'<div class="steps">{"".join(parts)}</div></div>')


def heading(eyebrow: str, plain: str, hi: str, sub: str = "") -> None:
    md(f'<div class="eyebrow">{e(eyebrow)}</div><div class="hl">{e(plain)} <em>{e(hi)}</em></div>'
       + (f'<div class="sub">{sub}</div>' if sub else ""))


def go(step: int) -> None:
    st.session_state.step = step
    st.rerun()


def star_color(r: float) -> str:
    return "var(--g)" if r >= 4 else ("var(--o)" if r >= 3 else "var(--r)")


def weekly(reviews: list[dict]) -> list[dict]:
    buckets = defaultdict(list)
    for r in reviews:
        d = date.fromisoformat(r["date"])
        buckets[d - timedelta(days=d.weekday())].append(r["rating"])
    return [{"week": w, "n": len(v), "avg": sum(v) / len(v)} for w, v in sorted(buckets.items())]


def sparkline(vals: list[float], w: int = 120, h: int = 38) -> str:
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals) or 1
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - 4 - (v - lo) / ((hi - lo) or 1) * (h - 8):.1f}" for i, v in enumerate(vals))
    return f'<svg width="{w}" height="{h}"><polyline points="{pts}" fill="none" stroke="#8B7CF6" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/></svg>'


def donut(shares: list[float], k: int) -> str:
    r, c, gap = 70, 2 * 3.14159 * 70, 4
    segs, off = [], 0.0
    for i, s in enumerate(shares):
        L = max(s * c - gap, 1)
        segs.append(f'<circle r="{r}" cx="90" cy="90" fill="none" stroke="{PALETTE[i % 5]}" stroke-width="26" '
                    f'stroke-dasharray="{L:.1f} {c:.1f}" stroke-dashoffset="{-off:.1f}" transform="rotate(-90 90 90)"/>')
        off += s * c
    return (f'<div style="display:grid;place-items:center;margin:8px 0 18px"><svg width="220" height="220" viewBox="0 0 180 180">'
            f'{"".join(segs)}<text x="90" y="92" text-anchor="middle" fill="#EEF2F7" style="font:800 40px Manrope,Inter,system-ui,sans-serif">{k}</text>'
            f'<text x="90" y="116" text-anchor="middle" fill="rgba(226,232,240,.5)" style="font:600 10px Inter,system-ui,sans-serif;letter-spacing:3px">THEMES</text></svg></div>')


def week_chart(series: list[dict]) -> str:
    W, H, L, R, T, B = 640, 250, 34, 34, 16, 34
    if not series:
        return ""
    n, mx = len(series), max(s["n"] for s in series)
    iw, ih = W - L - R, H - T - B
    bw = iw / n * 0.58
    out = [f'<line x1="{L}" y1="{T + ih * f:.0f}" x2="{W - R}" y2="{T + ih * f:.0f}" stroke="rgba(255,255,255,.08)"/>' for f in (0, .25, .5, .75, 1)]
    pts = []
    for i, s in enumerate(series):
        cx = L + iw * (i + .5) / n
        bh = ih * s["n"] / mx
        out.append(f'<rect x="{cx - bw / 2:.1f}" y="{T + ih - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="5" fill="url(#bar)"/>')
        y = T + ih - (s["avg"] - 1) / 4 * ih
        pts.append((cx, y))
        if i % max(1, n // 6) == 0:
            out.append(f'<text x="{cx:.0f}" y="{H - 10}" text-anchor="middle" fill="rgba(226,232,240,.45)" style="font:500 10px JetBrains Mono,ui-monospace,monospace">{s["week"].day} {s["week"].strftime("%b")}</text>')
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#0b2a1f" stroke="#5EE0A0" stroke-width="2.5"/>' for x, y in pts)
    axis = (f'<text x="{L - 8}" y="{T + 4}" text-anchor="end" fill="rgba(226,232,240,.45)" style="font:500 10px JetBrains Mono,ui-monospace,monospace">{mx}</text>'
            f'<text x="{L - 8}" y="{T + ih}" text-anchor="end" fill="rgba(226,232,240,.45)" style="font:500 10px JetBrains Mono,ui-monospace,monospace">0</text>'
            + "".join(f'<text x="{W - R + 8}" y="{T + ih - (v - 1) / 4 * ih + 4:.0f}" fill="rgba(226,232,240,.45)" style="font:500 10px JetBrains Mono,ui-monospace,monospace">{v}★</text>' for v in (1, 3, 5)))
    return (f'<svg viewBox="0 0 {W} {H}" width="100%"><defs><linearGradient id="bar" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#8B7CF6"/><stop offset="1" stop-color="#8B7CF6" stop-opacity=".35"/></linearGradient>'
            f'<linearGradient id="ln" x1="0" x2="1"><stop offset="0" stop-color="#5EE0A0"/><stop offset="1" stop-color="#6CC7F7"/></linearGradient></defs>'
            f'{"".join(out)}{axis}<polyline points="{line}" fill="none" stroke="url(#ln)" stroke-width="3"/>{dots}</svg>')


def ring(value: int, limit: int, label: str) -> str:
    c = 2 * 3.14159 * 34
    frac = min(value / limit, 1)
    col = "#5EE0A0" if value <= limit else "#EE6E7E"
    return (f'<div class="ring"><svg width="86" height="86" viewBox="0 0 86 86"><circle cx="43" cy="43" r="34" fill="none" '
            f'stroke="rgba(255,255,255,.1)" stroke-width="7"/><circle cx="43" cy="43" r="34" fill="none" stroke="{col}" '
            f'stroke-width="7" stroke-linecap="round" stroke-dasharray="{c * frac:.1f} {c:.1f}" transform="rotate(-90 43 43)"/>'
            f'<text x="43" y="49" text-anchor="middle" fill="#EEF2F7" style="font:700 17px Inter,system-ui,sans-serif">{value}</text></svg>'
            f'<div>of {limit}<br>{label}</div></div>')


def csv_summary(p: Path) -> str | None:
    try:
        with open(p, encoding="utf-8-sig") as f:
            dates = sorted(r["date"][:10] for r in csv.DictReader(f) if r.get("date"))
        return f"{len(dates):,} Groww reviews from Google Play · {nice(dates[0])} to {nice(dates[-1])}" if dates else None
    except Exception:
        return None


# ------------------------------------------------------------------ shared, memory-safe analysis
@st.cache_resource
def _shared():
    """Process-wide: one analysis at a time (free tier ≈ 1 GB RAM) + a small result cache."""
    import threading
    from collections import OrderedDict
    return {"lock": threading.Lock(), "cache": OrderedDict()}


def run_analysis(path: Path, weeks: int, ratings: set | None, say) -> dict:
    import copy
    import gc
    import time
    import uuid
    from datetime import datetime, timezone
    from m5_pulse.run_pipeline import analyse
    sh = _shared()
    st_ = path.stat()
    key = (str(path), st_.st_size, int(st_.st_mtime), weeks, tuple(sorted(ratings)) if ratings else None)
    if not sh["lock"].acquire(blocking=False):
        say("Another analysis is running on this server · waiting for it to finish")
        sh["lock"].acquire()
    try:
        hit = sh["cache"].get(key)
        if hit and time.time() - hit[0] < 3 * 3600:
            say("Same reviews and settings were analysed recently · reusing that result")
            state = copy.deepcopy(hit[1])
        else:
            state = analyse(path, weeks=weeks, ratings=ratings, progress=say)
            sh["cache"][key] = (time.time(), copy.deepcopy(state))
            while len(sh["cache"]) > 4:
                sh["cache"].popitem(last=False)
            gc.collect()
    finally:
        sh["lock"].release()
    # fresh run id per visitor so approvals and notes entries stay separate
    state["run_id"] = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"
    return state


# ------------------------------------------------------------------ state
ss = st.session_state
ss.setdefault("step", 1)
ss.setdefault("src", "collected")
ss.setdefault("weeks", 12)
ss.setdefault("rating_opt", "All ratings")
state = ss.get("pulse_state")
if ss.step > 1 and not state:
    ss.step = 1

# ================================================================== STEP 1 · LOAD
if ss.step == 1:
    topbar(1)
    heading("Step 01 · Load", "Choose what to", "listen to",
            "Pick where the reviews come from, how far back to look and which star ratings to include.")

    summary = csv_summary(REAL_CSV) if REAL_CSV.exists() else None
    cards = [("collected", "grad", icon("search"), "Collected reviews",
              summary or f"Fetch the latest public Groww reviews from Google Play (last 12 weeks)."),
             ("upload", "flat", icon("upload", "#EEF2F7"), "Upload a CSV", "Your own export with review_id, date, rating and review_text columns.")]
    for key, icls, icon, title, desc in cards:
        on = ss.src == key
        with st.container(key=f"g_src_{key}_{'on' if on else 'off'}"):
            md(f'<div class="check {"on" if on else ""}">{"✓" if on else ""}</div><div class="ico {icls}">{icon}</div>'
               f'<div class="ctitle">{e(title)}</div><div class="cmut" style="margin-bottom:8px">{e(desc)}</div>')
            if on and key == "upload":
                ss.upload = st.file_uploader("CSV file", type="csv", label_visibility="collapsed")
            elif not on and st.button("Use this source", key=f"pick_{key}"):
                ss.src = key
                st.rerun()

    with st.container(key="g_settings"):
        md('<div class="lbl">Time range</div>')
        w = st.segmented_control("Time range", list(WEEK_OPTS), default=ss.weeks, key="weeks_ctl",
                                 format_func=lambda x: f"{x} weeks", label_visibility="collapsed")
        ss.weeks = w or ss.weeks
        md('<div class="lbl" style="margin-top:22px">Ratings</div>')
        r = st.pills("Ratings", list(RATING_OPTS), default=ss.rating_opt, key="rating_ctl", label_visibility="collapsed")
        ss.rating_opt = r or ss.rating_opt

    src_label = "Google Play" if ss.src == "collected" else ("Your CSV" if ss.src == "upload" else "Synthetic demo")
    md(f'<div class="chips"><span class="chip">{src_label}</span><span class="chip">{ss.weeks} weeks</span>'
       f'<span class="chip">{e(ss.rating_opt)}</span></div>')

    if st.button("Run analysis  →", type="primary", width="stretch", key="run"):
        path = None
        if ss.src == "collected":
            if REAL_CSV.exists():
                path = REAL_CSV
            else:
                try:
                    from m5_pulse.fetch import fetch_reviews
                    with st.spinner("Fetching Groww reviews from Google Play…"):
                        path = fetch_reviews(weeks=12)
                except Exception as ex:
                    st.error(f"Couldn't fetch reviews from Google Play ({ex}). Upload a CSV instead.")
        elif ss.src == "upload":
            up = ss.get("upload")
            if up is None:
                st.error("Choose a CSV file first.")
            else:
                path = Path(tempfile.gettempdir()) / f"reviews_{up.file_id}.csv"
                path.write_bytes(up.getvalue())
        else:
            path = SYN_CSV
        if path:
            import time as _t
            t0 = _t.time()
            ss.pulse_state = None
            with st.status("Analysing reviews…", expanded=True) as status:
                try:
                    ss.pulse_state = run_analysis(Path(path), ss.weeks, RATING_OPTS[ss.rating_opt],
                                                  lambda m: status.write(f"{m}  ·  {int(_t.time() - t0)}s"))
                    ss.pulse_state["source_label"] = src_label
                    ss.pulse_decision = None
                    status.update(label=f"Done in {int(_t.time() - t0)}s", state="complete")
                except Exception as ex:
                    status.update(label="Analysis failed", state="error")
                    st.error(f"Analysis failed: {ex}")
            if ss.get("pulse_state") and ss.get("pulse_decision") is None and ss.step == 1:
                go(2)
    if st.button("No data yet? Try the synthetic demo set", type="tertiary", key="demo"):
        ss.src = "demo"
        st.rerun()

# ================================================================== STEP 2 · INSIGHTS
elif ss.step == 2:
    ins, reviews = state["insights"], state["reviews"]
    topbar(2)
    rlabel = ss.rating_opt.lower()
    heading("Step 02 · Insights", "Where users are", "getting stuck",
            f"{state['source_label']} · {state['stats']['weeks']} weeks · {e(rlabel)} · "
            f"{nice(ins['window']['start'])} to {nice(ins['window']['end'])}")
    if state["synthetic"]:
        st.warning("Synthetic demo data — not real user reviews. Use collected reviews for your deliverables.")
    c1, c2 = st.columns([1, 1])
    if c1.button("Build the pulse  →", type="primary", width="stretch"):
        go(3)
    if c2.button("← Change reviews", type="tertiary"):
        go(1)

    series = weekly(reviews)
    total = len(reviews)
    stars = {s: sum(1 for r in reviews if r["rating"] == s) for s in range(1, 6)}
    unhappy = (stars[1] + stars[2]) / total
    fee = ins["fee_issue"]
    md(f'<div class="sgrid">'
       f'<div class="stat"><div class="big">{total:,} {sparkline([s["n"] for s in series])}</div><div class="slab">reviews analysed</div></div>'
       f'<div class="stat"><div class="big" style="color:var(--o)">{ins["avg_rating"]:.1f}★</div><div class="slab">average rating</div></div>'
       f'<div class="stat"><div class="big">{round(unhappy * 100)}%</div><div class="slab">unhappy (1–2★)</div></div>'
       f'<div class="stat"><div class="big" style="color:#F6CF8E">{fee["mention_count"]}</div><div class="slab">mention {e(fee["fee_name"].lower())} or similar charges</div></div>'
       f'</div>')

    themes = ins["themes"]
    top = ins["top_themes"]
    rows = []
    for i, t in enumerate(themes):
        share = t["review_count"] / total
        rank = f'<span class="rank">#{top.index(t["name"]) + 1}</span>' if t["name"] in top else ""
        rows.append(f'<div class="trow"><div class="sw" style="background:{PALETTE[i % 5]}"></div><div>{e(t["name"])}{rank}</div>'
                    f'<div class="mono">{t["review_count"]} · {round(share * 100)}% <span class="rt" style="color:{star_color(t["avg_rating"])}">{t["avg_rating"]:.1f}★</span></div></div>')
    md(f'<div class="gcard"><div class="ctitle">Theme map</div><div class="cmut">Up to 5 themes · top 3 ranked by volume × share of 1–2★ reviews</div>'
       f'{donut([t["review_count"] / total for t in themes], len(themes))}{"".join(rows)}</div>')

    mx = max(stars.values()) or 1
    bars = "".join(f'<div class="brow"><div>{s}★</div><div class="track"><div class="fill" style="width:{stars[s] / mx * 100:.0f}%;'
                   f'background:{"var(--g)" if s >= 4 else ("var(--o)" if s == 3 else "var(--r)")}"></div></div>'
                   f'<div class="mono" style="text-align:right">{stars[s]}</div></div>' for s in range(5, 0, -1))
    md(f'<div class="gcard"><div class="ctitle">Star split</div><div class="cmut">How the {total:,} reviews rate the app</div>{bars}'
       f'<div class="chips" style="margin-top:18px"><span class="chip good">{round((stars[4] + stars[5]) / total * 100)}% happy (4–5★)</span>'
       f'<span class="chip bad">{round(unhappy * 100)}% unhappy (1–2★)</span></div></div>')

    md(f'<div class="gcard"><div class="ctitle">Week by week</div><div class="cmut">Bars: reviews per week · Line: average rating</div>'
       f'{week_chart(series)}</div>')

    heading("Voice of the user", "Three quotes,", "unedited")
    for i, q in enumerate(ins["quotes"]):
        ti = next((j for j, t in enumerate(themes) if t["name"] == q["theme"]), 0)
        col = PALETTE[ti % 5]
        md(f'<div class="gcard"><div class="qmark" style="color:{col}">“</div><div class="qtext">{e(q["text"])}</div>'
           f'<div class="qfoot"><span class="tag" style="color:{col};background:{col}22">{e(q["theme"])}</span>'
           f'<span class="mono"><span style="color:{star_color(q["rating"])}">{q["rating"]}★</span> · {nice(q["date"])}</span></div></div>')

    heading("Recurring confusion", "The fee users", "misread")
    ev = "".join(f'<div class="qtext" style="font-size:.98rem;margin:8px 0;color:var(--mut)">“{e(x["text"])}” · {x["rating"]}★</div>'
                 for x in fee["evidence"][:3])
    md(f'<div class="gcard"><div class="big" style="font-size:2rem">{e(fee["fee_name"])}</div>'
       f'<div class="slab">{fee["mention_count"]} reviews · detected by {e(fee["method"])}'
       f'{" · low confidence" if fee.get("low_confidence") else ""}</div>'
       f'<div class="qtext">{e(fee.get("confusion_summary", ""))}</div>{ev}</div>')

# ================================================================== STEP 3 · PULSE
elif ss.step == 3:
    pulse, exp = state["pulse"], state["explainer"]
    topbar(3)
    heading("Step 03 · Pulse", "This week's pulse is", "ready",
            "An internal note for the product team, and a neutral fee explainer the support team can reuse.")
    c1, c2 = st.columns([1, 1])
    if c1.button("Review & approve  →", type="primary", width="stretch"):
        go(4)
    if c2.button("← Back to insights", type="tertiary"):
        go(2)

    llm = provider_info()
    mode = lambda m: "written by the LLM" if m == "llm" else ("rule-based (no LLM key)" if not llm["has_key"] else "template fallback")
    with st.container(key="g_md_pulse"):
        md(f'{ring(pulse["word_count"], 250, "words")}<div class="ctitle">Weekly product pulse</div>'
           f'<div class="cmut">Themes, quotes, one key observation, 3 actions · {mode(pulse["method"])}</div>')
        st.markdown(pulse["markdown"])
        st.download_button("Download pulse (.md)", pulse["markdown"], file_name=Path(pulse["path"]).name, key="dl_pulse")
    with st.container(key="g_md_fee"):
        md(f'{ring(len(exp["bullets"]), 6, "bullets")}<div class="ctitle">Fee explainer · support snippet</div>'
           f'<div class="cmut">Facts only, grounded in the official Groww scheme pages · {mode(exp["method"])}</div>')
        st.markdown(exp["markdown"])
        st.download_button("Download explainer (.md)", exp["markdown"], file_name=Path(exp["path"]).name, key="dl_fee")

# ================================================================== STEP 4 · APPROVE
elif ss.step == 4:
    plan = state["plan"]
    topbar(4)
    heading("Step 04 · Approve", "Nothing is shared", "until you say so",
            "Approving runs two MCP tools. The email is saved as a draft and is never sent.")
    md('<div class="gcard" style="display:flex;gap:18px"><div class="ico gr" style="flex:none">'+icon("doc", "#5EE0A0")+'</div><div>'
       '<div class="mono" style="font-size:1.05rem;color:var(--ink)">append_to_doc</div>'
       '<div class="cmut" style="margin:8px 0 0">Adds the date, top themes, weekly pulse, fee issue, explanation bullets and '
       'source links to the Weekly Pulse notes doc.</div></div></div>'
       '<div class="gcard" style="display:flex;gap:18px"><div class="ico pu" style="flex:none">'+icon("mail", "#8B7CF6")+'</div><div>'
       '<div class="mono" style="font-size:1.05rem;color:var(--ink)">create_email_draft</div>'
       f'<div class="cmut" style="margin:8px 0 0">Subject: {e(plan["email"]["subject"])}. Body: the pulse plus the fee '
       'snippet. Draft only.</div></div></div>')
    with st.expander("See the exact payloads"):
        st.json(plan["doc_entry"], expanded=False)
        st.text_area("Email body", plan["email"]["body"], height=220, disabled=True)

    decision = ss.get("pulse_decision")
    with st.container(key="g_approve"):
        if decision is None:
            name = st.text_input("Your name", placeholder="Who is approving?")
            if st.button("Approve & run both  →", type="primary", width="stretch", disabled=not name.strip()):
                picked = "both"
            else:
                picked = None
            c1, c2, c3 = st.columns(3)
            if c1.button("Doc only", width="stretch", disabled=not name.strip()):
                picked = "doc"
            if c2.button("Draft only", width="stretch", disabled=not name.strip()):
                picked = "draft"
            if c3.button("Reject", width="stretch"):
                picked = "reject"
            if picked:
                from m5_pulse.run_pipeline import execute
                with st.spinner("Calling MCP tools…" if picked != "reject" else "Recording your decision…"):
                    ss.pulse_decision = execute(state, picked, approved_by=name.strip() or "operator")
                st.rerun()
        else:
            if decision["mcp"]:
                md(f'<div class="ctitle">Done · {decision["tool_calls"]} tool call(s)</div>'
                   f'<div class="cmut">Approved by {e(decision.get("token", {}).get("approved_by", ""))} · '
                   f'run {e(state["run_id"])} · MCP tools on server: {", ".join(decision["mcp"]["server_tools"])} (no send tool)</div>')
                for res in decision["mcp"]["results"]:
                    ok = res.get("status") in ("appended", "draft_created", "skipped_duplicate")
                    md(f'<div class="chips"><span class="chip {"good" if ok else "bad"}">{e(res["tool"])} → {e(res.get("status", ""))}</span>'
                       f'<span class="chip mono">{e(", ".join(res.get("files", [])) or res.get("doc", "") or res.get("error", ""))}</span></div>')
                notes = ROOT / cfg["mcp"]["notes_md"]
                if notes.exists():
                    with st.expander("Notes doc · appended entry"):
                        st.markdown(notes.read_text(encoding="utf-8").split("\n---\n")[-1])
                    st.download_button("Download notes doc", notes.read_bytes(), file_name="notes_log.md")
                drafts = sorted((ROOT / cfg["pulse"]["out_dir"]).glob(f"email_draft_*_{state['run_id'][-6:]}.eml"))
                if drafts:
                    st.download_button("Download email draft (.eml)", drafts[-1].read_bytes(), file_name=drafts[-1].name)
            else:
                md('<div class="ctitle">Rejected</div><div class="cmut">No MCP tool was called. Nothing was written.</div>')
            if st.button("Start a new week  →", type="primary", width="stretch"):
                ss.step, ss.pulse_state, ss.pulse_decision = 1, None, None
                st.rerun()
    if decision is None and st.button("← Back to the pulse", type="tertiary"):
        go(3)

md('<div class="foot">Groww Review Pulse · public Play Store reviews · facts-only, no investment advice</div>')
