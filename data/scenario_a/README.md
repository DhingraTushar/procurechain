# Scenario A (dev data) - Bid Leveling

Package `PKG-ELEC-01`: three low-voltage switchboards (`SWBD-01` to `SWBD-03`) for a fictional
project, "Project Meridian, Data Hall A". This is the DEV scenario: we tune prompts on it.
The unseen holdout scenario lives elsewhere and is not described here.

## Files

| File | What it is |
|---|---|
| `spec.pdf` | 3-page specification section with six scope items (SC-01 to SC-06) and technical ratings |
| `bids/bid_harborline.pdf` | 2-page bid from Harborline Electrical Supply (fictional) |
| `bids/bid_pinecrest.pdf` | 2-page bid from Pinecrest Power Systems (fictional) |
| `bids/bid_alderwood.pdf` | 2-page bid from Alderwood Switchgear Co. (fictional) |
| `bid_leveling_answer_key.json` | Correct answers, used for tuning and tests only. The agent never reads it |
| `build_pdfs.py` | Script that generates the four PDFs (`pip install reportlab`, then `python data/scenario_a/build_pdfs.py`) |

## How the data was made

- **Everything is fictional.** All three companies, the project, bid numbers, prices and dates
  are invented, and every page says so in its footer. No real manufacturer, product or model
  number appears. Equipment is described only by generic ratings (for example "2000 A, 480Y/277 V, 65 kA").
- **Specification.** Written by us in the general style of public facilities guide
  specifications (Part 1 General, Part 2 Products, Part 3 Execution). The wording is original,
  and no text was copied from a published specification.
  Public reference for the style: Whole Building Design Guide, UFGS specifications, https://www.wbdg.org
  TODO (team): if a specific UFGS section was consulted, name its exact section and URL here.
- **Bids.** Written by us. Prices were chosen so the leveling arithmetic can be checked by hand.

## Planted traps (what a good Bid Leveling run must catch)

| ID | Bid | Trap |
|---|---|---|
| EXCL-01 | Harborline, page 2, note 6 | Start-up and commissioning (SC-04) is excluded in a footnote-style note, while the cover text says the bid "covers the supply described in the specification". The price table has no SC-04 line |
| COND-01 / COND-02 | Pinecrest, page 2, note 2 | Price held only 15 days, then copper-index escalation up to 6%. The price page just says "see following page" |
| MISS-01 | Alderwood | Operator training (SC-05) is never mentioned. Correct status is "Not mentioned", not "Excluded" |
| Lead times | all | 22, 24 and 18 weeks. Passed on to Delivery Risk in `award_items` |

## Expected result (summary of the answer key)

| Vendor | Base total (USD) | Plug (USD) | Leveled total (USD) | Quoted lead time |
|---|---|---|---|---|
| Harborline | 414,000 | 21,750 (SC-04) | 435,750 | 22 weeks |
| Pinecrest | 454,000 | none | 454,000 | 24 weeks |
| Alderwood | 471,500 | 5,750 (SC-05) | 477,250 | 18 weeks |

Plug = median of the other two bidders' prices for that scope item, labelled as an assumption.
Recommended award: Harborline. The gap to second place is 4.19%, and the plug is 5.25% of
the recommended bid. Neither review trigger fires (3% and 10%), so a correct run lands on
confidence alone.
