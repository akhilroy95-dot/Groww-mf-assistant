# Google Stitch prompt — HDFC Fund Facts Assistant

Paste this into Stitch (stitch.withgoogle.com) → Web app. For a closer colour match, also attach a screenshot of a groww.in mutual fund page as a reference image.

---

Design a single-page, professional, desktop-first (responsive) web app called **"HDFC Fund Facts Assistant"**. It is a facts-only chat assistant that answers questions about HDFC Mutual Fund schemes listed on Groww. Make it clean, minimal and trustworthy, in the style of a modern Indian investing app (Groww-like): lots of white space, soft rounded cards, thin borders, no gradients, no stock photos, no illustrations of people.

**Colour palette: use ONLY these colours**
- Primary green `#00D09C` (buttons, user chat bubble, active states)
- Dark green `#00B386` (links, hover, labels)
- Green tint `#E6FAF5` (badges, subtle highlights)
- Text primary `#44475B`, text secondary `#7C7E8C`
- Borders `#E9E9EB`, page background `#F8F9FA`, cards `#FFFFFF`
- Alert/refusal accent `#EB5B3C` (used sparingly, only for refusal/blocked labels)

**Typography:** Inter (or a similar geometric sans-serif). Headings semi-bold, body 15–16px, generous line height.

**Layout (top to bottom)**
1. **Top bar:** small round green logo mark + "HDFC Fund Facts Assistant". On the right, a subtle pill "Facts-only · No advice".
2. **Hero (compact, not full-screen):** H1 "Ask about HDFC Mutual Fund schemes". Subtext: "Hi! I answer factual questions about HDFC Mutual Fund schemes listed on Groww." Below it a green-tint pill: **"Facts-only. No investment advice."**
3. **Scope strip:** 5 small outlined chips: HDFC Mutual Fund (AMC), Large Cap, Flexi Cap, ELSS Tax Saver, Mid Cap.
4. **Example questions:** 3 clickable suggestion chips:
   - "What is the expense ratio of HDFC Mid Cap Fund?"
   - "What is the lock-in period for HDFC ELSS Tax Saver?"
   - "What is the exit load of HDFC Flexi Cap Fund?"
5. **Chat area** (centred column, max width ~880px):
   - User message: right-aligned green bubble, white text.
   - Assistant answer card: left-aligned white card with a thin border. Inside it:
     - a small uppercase label (e.g. "ANSWER" in dark green; "FACTS ONLY" / "PERSONAL DATA BLOCKED" in the alert colour)
     - the answer text (max 3 sentences)
     - a row "Source:" followed by one link
     - a muted line "Last updated from sources: 06 Dec 2026"
   - Show 3 sample exchanges:
     1. Q "What is the expense ratio of HDFC Mid Cap Fund?" → ANSWER "Expense ratio of HDFC Mid Cap Fund Direct Growth: 0.73%." with source link groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth
     2. Q "Should I buy HDFC Mid Cap?" → FACTS ONLY card: "I can't give investment advice or recommend whether to buy, sell or choose a fund. I can share facts such as expense ratio, exit load, minimum SIP, lock-in, riskometer or benchmark." with source link amfiindia.com/investor
     3. A loading state card: "Searching official sources…" with a subtle animated dots indicator
6. **Sticky bottom input bar:** a wide rounded text input with placeholder "e.g. What is the exit load of HDFC Mid Cap Fund?" and a green "Ask" button. Small helper text underneath: "Don't enter PAN, Aadhaar, account numbers, OTPs, phone or email."
7. **Footer (muted, small):** "Answers come only from official public pages, with one source link each. This assistant does not provide investment advice, recommendations or performance comparisons. Mutual fund investments are subject to market risks; read all scheme-related documents carefully."

**Do not include:** charts, returns or performance numbers, login or sign-up, portfolio or account screens, testimonials, pricing, the Groww logo or any brand logo.

**States to design:** empty state (hero + examples visible, no messages), conversation state (as above), mobile view (chips wrap, input stays sticky).

Export as HTML/CSS (Tailwind is fine). Give the key elements stable ids: `examples` (example chips container), `chat` (message list), `ask` (form), `q` (input), `send` (button), `welcome`, `disclaimer`.

---

### After exporting
1. Download the zip from Stitch → rename/keep it as `stitch_hdfc_fund_facts_assistant.zip`.
2. Put it in the project root and tell Claude: "use stitch_hdfc_fund_facts_assistant.zip to create the UI".
3. Claude unpacks it into `public/`, wires it to `/api/meta` and `/api/ask`, and updates architecture.md and implementation.md.

> The hex values above match the green-and-grey palette used on groww.in. They're not an official brand spec, so check them with a colour picker on the live site if exact colours matter.
