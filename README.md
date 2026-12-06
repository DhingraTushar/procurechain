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
python3 -m venv .venv
source .venv/bin/activate        # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env             # fill in endpoint, key, model
```

Works with any OpenAI-compatible endpoint. We used the Gemini API free tier.

## Run

```bash
python -m procure.pipeline data/scenario_a     # -> out/report.md, out/report.json
python -m procure.server                       # MCP server (stdio)
npx @modelcontextprotocol/inspector python -m procure.server
```

Each step's raw output is also saved under `out/runs/<run_id>/`.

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

TODO: table from `python -m scripts.measure data/scenario_a 3`

Cost figures use paid-tier list prices (Dec 2026); we ran on the free tier.

## Evaluation

`data/holdout_b` was put together by one of us without the others seeing it, and its answers
(`eval/gold_b.json`) were written before any agent ran on it.

```bash
python -m eval.run_eval data/holdout_b eval/gold_b.json
```

TODO: results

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
- TODO

## Team

TODO: names, IIT Bombay
