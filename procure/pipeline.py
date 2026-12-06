"""Runs the three specialists in order on one scenario folder.

Expected layout:
    scenario.json          {"package_id": "...", "as_of": "YYYY-MM-DD"}  (as_of optional)
    spec.pdf
    bids/*.pdf
    submittals/<ITEM>.pdf  (file name = item id)
    schedule.csv
    po.csv

    python -m procure.pipeline data/scenario_a
"""

import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from procure.common.handoff import recommended_vendor
from procure.specialists import bid_leveling, delivery_risk, submittal_compliance


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def run(scenario_dir: str, out_dir: str = "out") -> dict:
    sc = Path(scenario_dir)
    if not (sc / "scenario.json").exists():
        raise FileNotFoundError(f"no scenario.json in {sc}")
    meta = json.loads((sc / "scenario.json").read_text())
    package_id = meta["package_id"]
    # the schedule and POs describe one day; without this, delivery risk would use the real date
    # and the same scenario would give different slack (and stale flags) every time it is run
    as_of = meta.get("as_of")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    log_dir = Path(out_dir) / "runs" / run_id  # every step's output kept for debugging
    t0 = time.time()

    bids = sorted(str(p) for p in (sc / "bids").glob("*.pdf"))
    bid = bid_leveling.run(package_id, str(sc / "spec.pdf"), bids).model_dump()
    _save(log_dir / "01_bid_leveling.json", bid)

    vendor = recommended_vendor(bid)
    subs = []
    for pdf in sorted((sc / "submittals").glob("*.pdf")):
        res = submittal_compliance.run(package_id, pdf.stem, str(sc / "spec.pdf"), str(pdf), vendor).model_dump()
        subs.append(res)
        _save(log_dir / f"02_submittal_{pdf.stem}.json", res)

    risk_kwargs = {"as_of": as_of} if as_of else {}
    risk = delivery_risk.run(
        package_id, str(sc / "schedule.csv"), str(sc / "po.csv"), bid, subs, **risk_kwargs
    ).model_dump()
    _save(log_dir / "03_delivery_risk.json", risk)

    results = [bid, *subs, risk]
    report = {
        "run_id": run_id,
        "package_id": package_id,
        "scenario": str(sc),
        "as_of": as_of,
        "results": results,
        "needs_human_review": any(r["needs_human_review"] for r in results),
        "total_latency_s": round(time.time() - t0, 2),
        "total_cost_usd": round(sum(r["meta"]["est_cost_usd"] for r in results), 5),
    }
    _save(log_dir / "report.json", report)
    _save(Path(out_dir) / "report.json", report)
    (Path(out_dir) / "report.md").write_text(to_markdown(report), encoding="utf-8")
    return report


def to_markdown(report: dict) -> str:
    lines = [
        f"# {report['package_id']}",
        f"run `{report['run_id']}` | {report['total_latency_s']}s | ${report['total_cost_usd']}",
        "",
    ]
    for r in report["results"]:
        flag = "NEEDS REVIEW" if r["needs_human_review"] else "ok"
        lines.append(f"## {r['specialist']} -- confidence {r['confidence']:.2f}, {flag}")
        lines += [f"- review: {reason}" for reason in r["review_reasons"]]
        for f in r["findings"]:
            lines.append(f"- **{f['status']}** {f['summary']} ({f['confidence']:.2f})")
            for c in f["citations"]:
                where = f"p.{c['page']}" if c.get("page") else f"row {c.get('row')}"
                check = "verified" if c["verified"] else "UNVERIFIED"
                lines.append(f'    - {c["source_file"]} {where} [{check}]: "{c["quote"]}"')
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m procure.pipeline <scenario_dir>")
    rep = run(sys.argv[1])
    print(f"{rep['run_id']}  review={rep['needs_human_review']}  {rep['total_latency_s']}s  ${rep['total_cost_usd']}")
    print("-> out/report.md")
