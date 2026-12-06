# average cost/time per specialist over a few runs, for the README table
# usage: python -m scripts.measure data/scenario_a 3

import sys
from collections import defaultdict

from procure import pipeline

scenario = sys.argv[1] if len(sys.argv) > 1 else "data/scenario_a"
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3

metas = defaultdict(list)
for i in range(runs):
    print(f"run {i + 1}/{runs}...", flush=True)
    for r in pipeline.run(scenario)["results"]:
        metas[r["specialist"]].append(r["meta"])

print()
print("| Specialist | Model | Tokens in / out | Cost per run (USD) | Time per run (s) |")
print("|---|---|---|---|---|")
for name, ms in metas.items():
    n = len(ms)
    tok_in = sum(m["input_tokens"] for m in ms) / n
    tok_out = sum(m["output_tokens"] for m in ms) / n
    cost = sum(m["est_cost_usd"] for m in ms) / n
    secs = sum(m["latency_s"] for m in ms) / n
    print(f"| {name} | {ms[0]['model']} | {tok_in:.0f} / {tok_out:.0f} | {cost:.4f} | {secs:.1f} |")
print(f"\naveraged over {runs} runs of {scenario}; compliance is per data sheet")
