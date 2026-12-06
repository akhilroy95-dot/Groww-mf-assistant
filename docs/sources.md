# Source list

## Corpus — scraped and indexed (phase 2; links inside these pages are NOT followed)
| # | id | Type | URL |
|---|---|---|---|
| 1 | hdfc_amc | AMC overview | https://groww.in/mutual-funds/amc/hdfc-mutual-funds |
| 2 | hdfc_large_cap | Large Cap | https://groww.in/mutual-funds/hdfc-large-cap-fund-direct-growth |
| 3 | hdfc_flexi_cap | Flexi Cap | https://groww.in/mutual-funds/hdfc-equity-fund-direct-growth |
| 4 | hdfc_elss | ELSS (tax saver) | https://groww.in/mutual-funds/hdfc-elss-tax-saver-fund-direct-plan-growth |
| 5 | hdfc_mid_cap | Mid Cap | https://groww.in/mutual-funds/hdfc-mid-cap-fund-direct-growth |

## Official links used in guardrail responses (cited, not scraped)
| # | Used for | URL |
|---|---|---|
| 6 | Refusals (advice/opinion, PII) — AMFI investor education | https://www.amfiindia.com/investor |
| 7 | Performance questions — official HDFC MF factsheets | https://www.hdfcfund.com/investor-services/factsheets |
| 8 | Statement questions — HDFC MF request statement page | https://www.hdfcfund.com/investor-services/request-statement |

> The Milestone 4 brief asks for 15–25 URLs. Per this build's scope only the 5 pages above are scraped.
> To reach 15–25, add more official pages (HDFC MF KIM/SID pages, SEBI/AMFI investor pages) to
> `config.yaml → sources` and re-run `python run_pipeline.py`.

## Milestone 5 — review source
| # | Used for | URL |
|---|---|---|
| 9 | Public user reviews (fetched by `scripts/fetch_reviews.py`) | https://play.google.com/store/apps/details?id=com.nextbillion.groww |

Fee explainer links come from the indexed official pages above (Groww scheme pages). Fallbacks are #6 and #7.
