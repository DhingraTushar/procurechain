# Scenario B (holdout)

Used only for the final evaluation. Nobody tuned prompts on it.

Package PKG-ELEC-02, Section 26 36 23 automatic transfer switches: ATS-01 (1200 A) and ATS-02 (600 A).
Different equipment, companies and numbers from scenario A so it actually tests generalisation.

| File | What it is |
|---|---|
| spec.pdf | Spec: scope SCP-01 to SCP-06, requirements REQ-2.1.x / REQ-3.1.x, 60-day pricing, 16-week delivery |
| bids/bid_bluestone.pdf, bid_kestrel.pdf, bid_redfern.pdf | Three bids against that spec |
| submittals/ATS-01.pdf | Bluestone's data sheet for ATS-01 |
| schedule.csv, po.csv | Six items for the generator plant, same columns as scenario A |
| build_pdfs.py | Generates all the PDFs (`python data/holdout_b/build_pdfs.py`, needs reportlab) |

Correct answers are in `eval/gold_b.json` and were written before the documents.

All companies are fictional and labelled as such. No real product model numbers. Spec structure is
adapted from public UFGS Division 26 specs (WBDG), same as scenario A.
