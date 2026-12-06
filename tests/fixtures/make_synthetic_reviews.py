"""Builds tests/fixtures/reviews_synthetic_test.csv — SYNTHETIC reviews for pipeline tests only.
These are NOT real user reviews and must never be quoted as real. Use scripts/fetch_reviews.py for real data."""
import csv, random
from datetime import date, timedelta
random.seed(7)
T = {
 "fee": (["Money deducted when I redeemed my mutual fund, nobody told me there is a charge on redemption.",
          "I withdrew my SIP after 8 months and got less amount than shown. Why was money cut on redemption?",
          "Exit load was charged when I sold my fund units, this was not clearly shown before I confirmed.",
          "Hidden charges! Redeemed my mutual fund and around 1% was deducted from the amount.",
          "Why is there a fee when I withdraw from my fund? Value shown and amount credited were different.",
          "Charged exit load on my mid cap fund redemption, I did not know the 1 year rule.",
          "Sold my mutual fund units and the amount received was lower, some charge was deducted without warning.",
          "Got exit load deducted on redemption within a year. Please show this clearly on the sell screen.",
          "Redemption amount less than current value, there should be a clear message about deduction on withdraw.",
          "I was charged when I redeemed my SIP units early. Not transparent at all about this charge.",
          "Exit charge applied on my fund when I sold after 6 months, app never warned me before redeeming.",
          "Money cut while withdrawing from mutual fund. Customer care said it is exit load, should be shown upfront.",
          "What is this stamp duty deducted on every SIP installment? Small amount but no explanation."], (1, 2)),
 "withdraw": (["Withdrawal money not credited to my bank account even after 5 days, very bad experience.",
               "Redeemed my fund on Monday, amount still pending in my account. Stuck money is scary.",
               "Sold units but money not received in bank yet, status shows processing for days.",
               "Withdrawal takes too long compared to other apps, please fix the transfer delay.",
               "My redemption is stuck, no update on when money will reach my bank account.",
               "Bank transfer after withdrawal is very slow and there is no tracking information."], (1, 3)),
 "sip": (["SIP installment failed again because autopay mandate did not work, missed the NAV date.",
          "My SIP order failed even though money was debited from bank, refund took a week.",
          "Mandate setup keeps failing, cannot start my SIP. Tried three times.",
          "SIP debited but units not allotted on time, order shows pending.",
          "Autopay for SIP is unreliable, installment skipped this month without any alert."], (1, 3)),
 "bug": (["App crashes every time I open the portfolio page after the latest update.",
          "Login OTP is not coming, stuck on loading screen. Please fix this bug.",
          "Very slow app since update, charts keep loading and sometimes shows server error.",
          "App hangs when I try to open fund details, have to restart many times.",
          "Getting error message while logging in, OTP verification fails repeatedly.",
          "After update the app is not working properly on my phone, frequent glitches."], (1, 3)),
 "support": (["Customer support never replies to my ticket, only automated chat responses.",
              "No proper customer care number, email support takes days to respond.",
              "Raised a complaint about my order, support executive gave no clear answer.",
              "Help section chat is useless, need a human support option for issues."], (1, 2)),
 "positive": (["Very easy to use app for mutual funds, simple interface and good for beginners.",
               "Best app to start SIP, smooth experience and clean design.",
               "Love the simple user friendly interface, investing in funds is very easy.",
               "Great app, helpful information on every fund and easy to track portfolio.",
               "Excellent experience so far, started my first SIP in minutes.",
               "Nice and simple app, direct mutual funds with zero commission is great."], (4, 5)),
}
N = {"fee": 26, "withdraw": 20, "sip": 16, "bug": 22, "support": 12, "positive": 30}
rows, i = [], 0
end = date(2026, 12, 5)
for theme, n in N.items():
    texts, (lo, hi) = T[theme]
    for k in range(n):
        t = texts[k % len(texts)]
        if k >= len(texts):
            t = t + random.choice([" Keep it up.", " Thanks.", " Recommended."] if theme == "positive"
                                  else [" Please look into it.", " Hope this gets fixed soon.", " Disappointed."])
        i += 1
        rows.append({"review_id": f"syn-{i:04d}", "date": (end - timedelta(days=random.randint(0, 68))).isoformat(),
                     "rating": random.randint(lo, hi), "review_text": t, "source": "synthetic", "app_version": "9.9.0"})
rows += [{"review_id": "syn-pii1", "date": "2026-12-01", "rating": 1, "review_text": "My PAN ABCDE1234F is linked but withdrawal not credited, call me 9876543210", "source": "synthetic", "app_version": ""},
         {"review_id": "syn-old1", "date": "2026-06-01", "rating": 2, "review_text": "Old review outside the window should be dropped.", "source": "synthetic", "app_version": ""},
         {"review_id": "syn-short", "date": "2026-12-02", "rating": 5, "review_text": "Good app", "source": "synthetic", "app_version": ""}]
random.shuffle(rows)
with open("tests/fixtures/reviews_synthetic_test.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "synthetic rows")
