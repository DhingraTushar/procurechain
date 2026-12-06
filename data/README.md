# Data: how every file was made

All data in this folder is **synthetic**, written by our team for this hackathon. No confidential
client data is used. Every company name is invented and marked `(fictional)`. Products are described
generically (e.g. "2000 A switchboard, 65 kA") with **no manufacturer model numbers**, so nothing here
can be mistaken for a real product.

## scenario_a/ (development set: we tuned on this)

One data-centre electrical package, `PKG-ELEC-01`, as of **2026-12-06**.

| File | What it is | How it was made |
|---|---|---|
| `schedule.csv` | 12 schedule activities, each needing one item (`item_id`), with need-by date and total float | Written by hand. Activity names and sequence follow a typical data-hall electrical fit-out |
| `po.csv` | 11 purchase orders (one item deliberately has no PO) | Written by hand. Lead times are illustrative round numbers, **not** market data |
| `spec.pdf`, `bids/`, `submittals/` | Bid Leveling and Compliance inputs | See `scenario_a/README.md` (P2) and the submittal notes (P3) |

### Planted situations in `schedule.csv` + `po.csv` (the answer key for scenario A)

| item_id | Planted situation | Expected result |
|---|---|---|
| GEN-01 | Promised ship 2027-05-08, needed 2027-04-20, zero float | High risk, late |
| XFMR-01 | Promised ship 2027-06-30, needed 2027-06-01 | High risk, late |
| ATS-01 | Scheduled, but no PO exists | High risk, flagged for review |
| SWBD-01 | Arrives a week before need-by, zero float | Medium; becomes **High** (likely slack +7 to -14 days) if Compliance returns "Revise and resubmit" (the hand-off) |
| SWBD-02 | Promised ship date is before the order date | Flagged as contradictory, sent to a human |
| UPS-01 | Last vendor update 47 days old | Stale; Medium, range straddles need-by |
| GND-01, PNL-01 | Already delivered | Low |
| CT-01, CBL-01, BUS-01, PDU-01 | Comfortable slack | Low |

## Item IDs shared across the suite

The switchboards match the Bid Leveling data: **`SWBD-01`** (2000 A main) and **`SWBD-02`** (800 A distribution),
both 480Y/277 V, 65 kA, awarded to *Northwind Electrical Supply (fictional)* at its quoted 16 weeks. Bids are dated
12 Oct 2026, so the two switchboard POs (PO-4501, PO-4502) are dated 2026-10-26. SWBD-01's promised ship date
(2027-03-29) is later than the quote implies; the PO date, not the quote, drives its risk. `SWBD-01` is also the item with a
submittal in `submittals/`, so all three specialists link up on it. When comparing vendors, Delivery Risk ignores
the "(fictional)" tag and punctuation.

## Public sources used

- Spec structure (Part 1 General, Part 2 Products, Part 3 Execution) follows the general style of the U.S. Unified
  Facilities Guide Specifications (UFGS), Whole Building Design Guide, https://www.wbdg.org. The wording is our own;
  no text was copied. Details in `scenario_a/README.md`.
- `schedule.csv` and `po.csv` use no outside source.

## holdout_b/ (unseen evaluation set)

A different package, made only by P4. Its answers go in `eval/gold_b.json` **before** any agent is run on it,
and P2 and P3 do not open it while building.
