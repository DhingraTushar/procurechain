# procurechain

Three specialist agents for procurement on a single equipment package, exposed as MCP tools.
Kaya AI Grand Challenge, Track 3.

- **level_bids**: puts 3+ bids on the same scope, flags exclusions and conditions, recommends an award
- **check_submittal**: checks a supplier data sheet against the spec, requirement by requirement
- **assess_delivery_risk**: ranks items likely to arrive late using the schedule, POs and the two results above
- **run_package_review**: runs all three in order

Delivery risk reads the awarded vendor and lead times from bid leveling, and the approve/resubmit
verdict from compliance, so a rejected submittal moves that item up the list.

## Setup

```bash
git clone https://github.com/DhingraTushar/procurechain.git
cd procurechain
python3 -m venv .venv            # Windows: python -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate, PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # fill in endpoint, key, model
```

Works with any OpenAI-compatible endpoint. We used the Gemini API free tier:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=<your key>
LLM_MODEL=gemini-3.5-flash
PRICE_IN_PER_MTOK=1.50
PRICE_OUT_PER_MTOK=9.00
```

`python -m scripts.smoke_llm` makes one small call to check the setup.

Delivery risk needs no key, so this works straight after `pip install`:

```bash
python -m procure.specialists.delivery_risk data/scenario_a
```

## Run

```bash
python -m procure.pipeline data/scenario_a     # -> out/report.md, out/report.json
python -m procure.server                       # MCP server (stdio)
npx @modelcontextprotocol/inspector python -m procure.server
```

Each step's raw output is also saved under `out/runs/<run_id>/`.

`scenario.json` holds the package id and the date the schedule and POs describe (`as_of`, 2026-12-06 for both
scenarios). Delivery risk measures slack and stale updates from that date, so a run next month gives the same
answer as ours.

## Connecting from another agent (MCP)

`python -m procure.server` starts an MCP server over stdio. Any MCP client can start it; for example, in a
client that reads an `mcpServers` config:

```json
{
  "mcpServers": {
    "procurechain": {
      "command": "/path/to/procurechain/.venv/bin/python",
      "args": ["-m", "procure.server"],
      "cwd": "/path/to/procurechain"
    }
  }
}
```

| Tool | Inputs | Hands on |
|---|---|---|
| `level_bids` | `package_id`, `spec_pdf`, `bid_pdfs` (3 or more) | `summary.recommended_vendor`, `summary.award_items` |
| `check_submittal` | `package_id`, `item_id`, `spec_pdf`, `submittal_pdf`, optional `awarded_vendor` | `summary.item_id`, `summary.item_status` |
| `assess_delivery_risk` | `package_id`, `schedule_csv`, `po_csv`, optional `bid_result`, `submittal_results`, `as_of` | `summary.ranked_items`, `summary.assumptions` |
| `run_package_review` | `scenario_dir` | all three results plus totals |

Paths are relative to the repo folder. `bid_result` and `submittal_results` take the JSON the other two tools
return, unchanged.

## Output

Every tool returns the same shape, defined in [procure/common/schemas.py](procure/common/schemas.py):
findings (each with citations and a confidence), a specialist-specific `summary`, an overall confidence,
`needs_human_review` with reasons, and model/latency/token/cost info.

A citation is a file, a page or row, and an exact quote. We search for the quote in the source before
accepting it; if it isn't there the finding is marked `Unclear` and gets zero confidence. Runs under 0.70
confidence are flagged for review. Arithmetic and ranking are done in Python, not by the model.

## Model and cost

`gemini-3.5-flash` by default. `gemini-4-hydrogen` also works but averaged ~96 s per call on the free tier
when we tested, so we switched.

One full run, from the saved metadata of each run (`out/runs/<run_id>/`):

| Specialist | Model | Model calls | Tokens in / out | Cost (USD) | Time, scenario A (s) | Time, holdout B (s) |
|---|---|---|---|---|---|---|
| Bid leveling (3 bids) | gemini-3.5-flash | 4 | 7,315 / 3,014 | 0.038 | 222.6 | 55.6 |
| Submittal compliance (1 data sheet) | gemini-3.5-flash | 1 | 2,000 / 1,690 | 0.018 | 84.0 | 24.2 |
| Delivery risk | none (Python) | 0 | 0 | 0 | 0.03 | 0.02 |
| Whole package | | 5 | | 0.056 | 306.7 | 79.8 |

Tokens and cost are from scenario A run `20261206-123409-c80072`; holdout run `20261206-124024-eb4767` cost
0.053 USD. Cost figures use paid-tier list prices (Dec 2026, 1.50 / 9.00 USD per million tokens in / out); we
ran on the free tier. Latency on the free tier varies a lot between runs: the same calls took three to four times
as long in the scenario A run as in the holdout run. The free tier also allows 20 requests per day per project,
which is about four full runs.

## Evaluation

`data/holdout_b` was put together by one of us without the others seeing it, and its answers
(`eval/gold_b.json`) were written before any agent ran on it.

```bash
python -m eval.run_eval data/holdout_b eval/gold_b.json
```

We ran it once, on run `20261206-124024-eb4767`:

| Metric | Result |
|---|---|
| Recommended vendor | Bluestone Electrical Products (correct; the scorer read False, see below) |
| Planted bid issues found | 4/4 |
| Compliance verdicts correct (ATS-01) | 4/4 |
| Planted late items in the top 3 | 2/2 |
| Citations verified in the source | 47/47 |
| Specialists that asked for human review | 2/3 |
| Total time / cost | 79.8 s / 0.053 USD |

At the time of the run the scorer compared vendor names exactly. The agent returned the name as printed in the
bid, "Bluestone Electrical Products (fictional)", and the answer file has "Bluestone Electrical Products", so the
metric read False. We left the answer file and the table above as they were. After the run we changed the scorer
to ignore the "(fictional)" tag, case and punctuation (the same rule delivery risk uses), which turns that
check True. Neither the agents nor the answers changed.

Bid leveling asked for review because the top two leveled totals were 2.5% apart (trigger: under 3%).
Compliance returned "Revise and resubmit" for ATS-01 (withstand rating 50 kA deviates, UL 1008 missing).

For comparison, the dev set (scenario A, which we tuned on) gives the expected answer on every check in
`data/scenario_a/README.md` and `data/README.md`: Northwind at a leveled 332,750 USD, with Pinecrest 2.78% higher,
and SWBD-01 moving to High risk after compliance returns "Revise and resubmit".

## Data

Synthetic, made by us. Company names are fictional. Sources and how each file was made:
[data/README.md](data/README.md).

## Tests

```bash
pytest -q
```

No model calls; these run in CI.

## Known limitations

- Only tested on two synthetic packages.
- Delivery risk buffers are fixed assumptions (listed in its output), not learned from real data.
- Model output varies between runs. On scenario A, Flash sometimes quoted scope items across wrapped table rows,
  so the quote failed verification and the item was dropped. We fixed this on the dev set before the holdout run
  (short scope quotes, with a fallback to the line that starts with the scope ID), but other layouts may break
  extraction in other ways. When a quote can't be verified, the item is marked Unclear and sent for review.
- One submittal per item, and only PDF text: scanned documents and drawings are not read.
- Vendor names are kept as printed, so the same company written two ways counts as two vendors in bid leveling.
  Delivery risk ignores "(fictional)" and punctuation when it matches vendors.

## Team

Tushar Dhingra, Tirth Sheth, Arjun, Vansh Goel. IIT Bombay, Student division, Track 3 (Vertical Agents).

MIT licence, see [LICENSE](LICENSE).
