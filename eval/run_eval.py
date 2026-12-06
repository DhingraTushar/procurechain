"""Score a pipeline run against answers written before the agents saw the scenario.

    python -m eval.run_eval data/holdout_b eval/gold_b.json
    python -m eval.run_eval data/holdout_b eval/gold_b.json --report out/report.json   # skip the rerun

gold file:
{
  "bid_leveling": {
    "recommended_vendor": "Northwind Electrical Supply (fictional)",
    "planted_issues": ["excludes rigging and offloading", "price valid for 15 days"]
  },
  "submittal_compliance": [
    {"item_id": "SWBD-01", "match": "short-circuit", "status": "Deviates"}
  ],
  "delivery_risk": {"late_items": ["GEN-01", "SWBD-02"]}
}
Any section can be left out if that specialist isn't being scored.
"""

import argparse
import json
import re
from pathlib import Path

from rapidfuzz import fuzz


def _vendor(name: str | None) -> str:
    # bids print "Acme Ltd (fictional)", answer files may say "Acme Ltd": same vendor
    name = re.sub(r"\(fictional\)", "", name or "", flags=re.I)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", name.lower()).split())


def _results(report: dict, name: str) -> list[dict]:
    return [r for r in report["results"] if r["specialist"] == name]


def score_bids(report: dict, gold: dict) -> dict:
    bids = _results(report, "bid_leveling")
    if not bids or not gold:
        return {}
    bid = bids[0]
    # look in summaries and quoted text -- the planted issue can surface in either
    texts = [f["summary"].lower() for f in bid["findings"]]
    texts += [c["quote"].lower() for f in bid["findings"] for c in f["citations"]]
    planted = gold.get("planted_issues", [])
    found = [p for p in planted if any(fuzz.partial_ratio(p.lower(), t) >= 80 for t in texts)]
    picked = bid["summary"].get("recommended_vendor")
    return {
        "bid_vendor_correct": bool(picked) and _vendor(picked) == _vendor(gold.get("recommended_vendor")),
        "bid_issues_found": f"{len(found)}/{len(planted)}",
    }


def score_compliance(report: dict, rows: list[dict]) -> dict:
    if not rows:
        return {}
    findings = [f for r in _results(report, "submittal_compliance") for f in r["findings"]]
    hits = 0
    for row in rows:
        matches = [
            f for f in findings if f.get("item_id") == row["item_id"] and row["match"].lower() in f["summary"].lower()
        ]
        hits += any(f["status"] == row["status"] for f in matches)
    return {"compliance_correct": f"{hits}/{len(rows)}"}


def score_risk(report: dict, gold: dict) -> dict:
    risks = _results(report, "delivery_risk")
    late = gold.get("late_items", [])
    if not risks or not late:
        return {}
    top3 = [x.get("item_id") for x in risks[0]["summary"].get("ranked_items", [])][:3]
    return {"late_items_in_top3": f"{sum(i in top3 for i in late)}/{len(late)}"}


def score(report: dict, gold: dict) -> dict:
    out = {}
    out |= score_bids(report, gold.get("bid_leveling", {}))
    out |= score_compliance(report, gold.get("submittal_compliance", []))
    out |= score_risk(report, gold.get("delivery_risk", {}))

    cites = [c for r in report["results"] for f in r["findings"] for c in f["citations"]]
    flagged = sum(r["needs_human_review"] for r in report["results"])
    out["citations_verified"] = f"{sum(c['verified'] for c in cites)}/{len(cites)}"
    out["flagged_for_review"] = f"{flagged}/{len(report['results'])}"
    out["total_time_s"] = report.get("total_latency_s")
    out["total_cost_usd"] = report.get("total_cost_usd")
    return out


def as_table(scores: dict) -> str:
    rows = "\n".join(f"| {k} | {v} |" for k, v in scores.items())
    return f"| metric | value |\n|---|---|\n{rows}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario")
    ap.add_argument("gold")
    ap.add_argument("--report", help="score an existing report.json instead of running the pipeline")
    args = ap.parse_args()

    if args.report:
        report = json.loads(Path(args.report).read_text())
    else:
        from procure import pipeline

        report = pipeline.run(args.scenario)

    table = as_table(score(report, json.loads(Path(args.gold).read_text())))
    out = Path("eval") / f"results_{Path(args.scenario).name}.md"
    out.write_text(f"run `{report['run_id']}` on `{args.scenario}`\n\n{table}\n", encoding="utf-8")
    print(table)
    print(f"\nsaved {out}")


if __name__ == "__main__":
    main()
