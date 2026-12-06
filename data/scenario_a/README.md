# Scenario A (dev data): Bid Leveling inputs

Package `PKG-ELEC-01`: two low-voltage switchboards, `SWBD-01` (2000 A main) and `SWBD-02`
(800 A distribution), for a fictional data-centre project. This is the DEV scenario: we tune on it.

## Files

| File | What it is |
|---|---|
| `spec.pdf` | The team's shared 3-page spec (Section 26 24 13). Scope items SCP-01 to SCP-06, technical requirements REQ-2.1.x / REQ-3.1.x, 60-day firm pricing, delivery within 18 weeks |
| `bids/bid_northwind.pdf` | 2-page bid, Northwind Electrical Supply (fictional) |
| `bids/bid_pinecrest.pdf` | 2-page bid, Pinecrest Power Systems (fictional) |
| `bids/bid_alderwood.pdf` | 2-page bid, Alderwood Switchgear Co. (fictional) |
| `bid_leveling_answer_key.json` | Correct answers for tuning and tests. The agent never reads it |
| `build_pdfs.py` | Regenerates the three bids (`pip install reportlab`, then `python data/scenario_a/build_pdfs.py`) |

## How the data was made

- **Everything is fictional.** Companies, project, bid numbers, prices and dates are invented, and every
  bid says so on its first page and in its footer. No real manufacturer or model number appears;
  equipment is described by generic ratings only ("2000 A, 480Y/277 V, 65 kAIC").
- **Spec.** Written by the team, adapted in structure from public UFGS Division 26 electrical
  specifications (Whole Building Design Guide, https://www.wbdg.org). Wording is our own.
- **Bids.** Written by P2 against that spec. Prices were chosen so the leveling can be checked by hand.

## Planted traps

| Bid | Trap | Where |
|---|---|---|
| Northwind | SCP-05 field start-up and commissioning is "by others", although the cover text claims the complete scope | page 2, note 5 |
| Pinecrest | Price firm for only 30 days (spec: 60) and a copper/steel surcharge clause (spec forbids it) | page 2, terms 1 and 2 |
| Pinecrest | Lead time 20 weeks (spec: 18) | page 1 |
| Alderwood | SCP-06 extended warranty is never mentioned. Correct status is "Not mentioned" | whole bid |

## Expected result

| Vendor | Base (USD) | Plug (USD) | Leveled (USD) | Lead time |
|---|---|---|---|---|
| Northwind | 312,500 | 20,250 (SCP-05) | **332,750** | 16 weeks |
| Pinecrest | 342,000 | none | 342,000 | 20 weeks |
| Alderwood | 336,000 | 14,500 (SCP-06) | 350,500 | 15 weeks |

Plug = median of the other bids' prices for that scope item, labelled as an assumption.
Recommended award: Northwind. The gap to Pinecrest is **2.78%**, under the 3% trigger, so the run is
deliberately sent to a person (`needs_human_review: true`). Plugs are 6.48% of Northwind's bid (trigger: 10%).

Northwind also supplied P3's `submittals/SWBD-01.pdf`, so the award hands off to Compliance: the bid
promises 65 kAIC, while the submittal shows 42 kAIC.
