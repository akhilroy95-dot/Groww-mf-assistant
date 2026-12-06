import sys, pathlib, html
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
NAV = '<header><nav><a href="/stocks">Stocks</a><a href="/fno">F&amp;O</a><a href="/mutual-funds">Mutual Funds</a></nav></header>'
FOOT = '<footer><p>Groww, Vaishnavi Tech Park, Bengaluru</p><a href="/contact">Contact Us</a></footer>'
def page(title, body): return f'<!DOCTYPE html><html><head><title>{html.escape(title)} - Groww</title><script>var x=1;</script></head><body>{NAV}<main>{body}</main>{FOOT}</body></html>'
def kv(label, value): return f'<div class="kv"><div class="label">{label}</div><div class="value">{value}</div></div>'
schemes = {
 "hdfc_mid_cap": dict(name="HDFC Mid Cap Fund Direct Growth", cat="Equity Mid Cap", risk="Very High Risk", lock="", er="0.73%", el="Exit load of 1% if redeemed within 1 year.", sip="₹100", lump="₹100", bm="NIFTY Midcap 150 Total Return Index", size="₹1,00,687.07 Cr", mgr="Chirag Setalvad (Jan 2013 - Present); Dhruv Muchhal (Jun 2023 - Present)", holdings=81),
 "hdfc_elss": dict(name="HDFC ELSS Tax Saver Fund Direct Plan Growth", cat="Equity ELSS", risk="Very High Risk", lock="ELSS • 3Y Lock-in", er="1.18%", el="Nil", sip="₹500", lump="₹500", bm="NIFTY 500 Total Return Index", size="₹15,108.43 Cr", mgr="Amar Kalkundrikar (Dec 2025 - Present); Dhruv Muchhal (Jun 2023 - Present)", holdings=64),
 "hdfc_large_cap": dict(name="HDFC Large Cap Fund Direct Growth", cat="Equity Large Cap", risk="Very High Risk", lock="", er="1.00%", el="Exit load of 1% if redeemed within 1 year.", sip="₹100", lump="₹100", bm="NIFTY 100 Total Return Index", size="₹37,466.30 Cr", mgr="Rahul Baijal (Jul 2022 - Present); Dhruv Muchhal (Jun 2023 - Present)", holdings=48),
 "hdfc_flexi_cap": dict(name="HDFC Flexi Cap Direct Plan Growth", cat="Equity Flexi Cap", risk="Very High Risk", lock="", er="0.74%", el="Exit load of 1% if redeemed within 1 year.", sip="₹100", lump="₹100", bm="NIFTY 500 Total Return Index", size="₹1,10,441.27 Cr", mgr="Dhruv Muchhal (Jun 2023 - Present); Amit Ganatra (Feb 2026 - Present)", holdings=90),
}
for sid, s in schemes.items():
    tags = f'<div class="tags"><span>{s["cat"]}</span><span>{s["risk"]}</span>' + (f'<span>{s["lock"]}</span>' if s["lock"] else '') + '</div>'
    body = f'''<h1>{s["name"]}</h1>{tags}
<h2>Return calculator</h2><p>Calculate the value of your SIP or one-time investment over time.</p>
<h2>Holdings ({s["holdings"]})</h2><p>Name, Sector, Instruments, Assets</p>
<h2>Minimum investments</h2>{kv("Min. for 1st investment", s["lump"])}{kv("Min. for 2nd investment", "₹100")}{kv("Min. for SIP", s["sip"])}
<div class="stats">{kv("Fund size (AUM)", s["size"])}{kv("Expense ratio", s["er"])}{kv("Min. SIP amount", s["sip"])}{kv("Fund benchmark", s["bm"])}</div>
<h2>Returns and rankings</h2><p>Category average and rank shown on the page.</p>
<h2>Exit load, stamp duty and tax</h2><h3>Exit load</h3><p>{s["el"]}</p>
<h3>Stamp duty on investment</h3><p>Stamp duty on investment: 0.005% (from July 1st, 2020)</p>
<h3>Tax implication</h3><p>If you redeem within one year, returns are taxed at 20%. If you redeem after one year, returns exceeding Rs 1.25 lakh in a financial year are taxed at 12.5%.</p>
<h2>Compare similar funds</h2><p>Fund name, 1Y, 3Y</p>
<h2>Fund management</h2><p>{s["mgr"]}</p>
<h2>About {s["name"]}</h2><p>{s["name"]} is a {s["cat"].replace("Equity ","")} mutual fund scheme from HDFC Mutual Fund. Launch date: 10 Dec 1999. The fund is benchmarked against the {s["bm"]}.</p>
<h2>Fund house</h2>{kv("Name", "HDFC Mutual Fund")}{kv("Date of Incorporation", "10 Dec 1999")}'''
    (out / f"{sid}.html").write_text(page(s["name"], body), encoding="utf-8")
amc = f'''<h1>HDFC Mutual Fund</h1>
<h2>Fund Categories</h2><p>Debt, Commodities, Hybrid, Equity, Others</p>
<h2>List of HDFC Mutual Fund in India</h2><p>Fund name, Fund size, 1Y return, 3Y return</p>
<h2>Key information about HDFC Mutual Fund</h2>
{kv("AMC name", "HDFC Asset Management Company Ltd.")}{kv("Total AUM", "₹9,33,671.14 Cr (as of end of last quarter)")}{kv("No. of schemes", "84")}
{kv("Date of Incorporation", "10 Dec 1999")}{kv("Date of SEBI approval", "30 Jun 2000")}
{kv("CEO", "Navneet Munot")}{kv("Managing Director", "Navneet Munot")}{kv("CIO, Equities", "Chirag Setalvad")}{kv("Head, Fixed Income", "Shobhit Mehrotra")}
{kv("Compliance Officer", "Supriya Sapre")}{kv("Investor Service Officer", "Sameer Sakseria")}{kv("Trustee Chairman", "Vimal Bhandari")}
{kv("Address", "HDFC House, 2nd Floor, H. T. Parekh Marg, 165-166, Backbay Reclamation, Churchgate, Mumbai 400020")}
<h2>View Mutual Funds from Other AMCs</h2><p>SBI, ICICI Prudential, Axis</p>'''
(out / "hdfc_amc.html").write_text(page("HDFC Mutual Fund", amc), encoding="utf-8")
print(sorted(p.name for p in out.iterdir()))
