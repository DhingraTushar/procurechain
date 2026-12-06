"""Schedule & Delivery Risk specialist (owner: P4).

Joins the schedule with purchase orders on item_id, gives every item an
arrival RANGE (optimistic / likely / pessimistic), computes slack against the
need-by date, ranks the items that will really hold up the job, and suggests
actions. Optional inputs from Bid Leveling and Submittal Compliance change the
result (this is the hand-off between specialists).

All dates, sums and rankings are plain Python, so the core is exact,
repeatable and costs nothing. Every allowance is a named assumption that is
printed in the output, never presented as an industry fact.

Hand-off keys read from the other specialists:
    bid_result["summary"]["award_items"]          list of {item_id, vendor, quoted_lead_time_weeks}
    submittal_results[i]["summary"]["item_id"]    with ["item_status"] as a plain string
    (a {item_id: status} dict in item_status also works)

Run it:  python -m procure.specialists.delivery_risk data/scenario_a --as-of 2026-12-06
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import date, timedelta

import pandas as pd

from procure.common.schemas import Citation, Finding, RunMeta, SpecialistResult

IS_STUB = False

# ---------------------------------------------------------------------------
# Assumptions: one place, printed in every output. Tune here, nowhere else.
# ---------------------------------------------------------------------------
ASSUMPTIONS = {
    "transit_days": 7,  # ship date -> on site
    "resubmittal_days": 21,  # one "revise and resubmit" cycle
    "stale_after_days": 14,  # PO update older than this is "stale"
    "stale_buffer_days": 14,  # extra delay assumed when updates are stale
    "pessimistic_lead_time_pct": 0.25,  # pessimistic = likely + 25% of lead time
    "review_threshold": 0.70,  # run confidence below this -> human review
}

DELIVERED = {"delivered", "received", "on site"}
SHIPPED = {"shipped", "in transit"}
RESUBMIT = {"revise and resubmit", "rejected"}
REQUIRED_SCHEDULE_COLS = {"item_id", "need_by_date"}
REQUIRED_PO_COLS = {"item_id", "vendor", "order_date", "quoted_lead_time_weeks"}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
# Own loader instead of common.docs.load_table: every cell has to stay text
# (dtype=str, blanks as ""), otherwise row quotes like "16" or "" stop matching.
def _load_table(path: str) -> pd.DataFrame:
    # dtype=str keeps every cell exactly as written, so cited quotes match the file
    df = pd.read_csv(path, dtype=str) if path.endswith(".csv") else pd.read_excel(path, dtype=str)
    df = df.fillna("")
    df["_row"] = range(2, len(df) + 2)  # row 1 is the header, as in Excel
    return df


def _norm(s: str) -> str:
    return " ".join(str(s).lower().split())


def _verify_row(c: Citation, df: pd.DataFrame) -> Citation:
    row = df[df["_row"] == c.row]
    cells = " ".join(str(v) for k, v in row.iloc[0].items() if k != "_row") if not row.empty else ""
    ok = bool(c.quote) and _norm(c.quote) in _norm(cells)
    return c.model_copy(update={"verified": ok})


def _vendor_key(name: str) -> str:
    # "Acme Electric (fictional)" and "Acme Electric" are the same vendor
    return re.sub(r"[^a-z0-9 ]", "", _norm(re.sub(r"\(fictional\)", "", str(name), flags=re.I))).strip()


def _date(s: str) -> date | None:
    try:
        return date.fromisoformat(str(s).strip()[:10])
    except ValueError:
        return None


def _num(s: str) -> float | None:
    try:
        return float(str(s).strip())
    except ValueError:
        return None


def _cite(df, row: dict, col: str, source: str) -> Citation | None:
    """Cite one cell of a table row, then verify it against the file."""
    value = str(row.get(col, "")).strip()
    if not value:
        return None
    c = Citation(source_file=source, row=int(row["_row"]), quote=value)
    return _verify_row(c, df)


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _submittal_status(submittal_results: list[dict] | None) -> dict[str, dict]:
    """item_id -> {"status": ..., "finding_ids": [...]} from Compliance results.

    Compliance runs once per item, so summary has item_id plus item_status as
    a string. A {item_id: status} dict or a list of
    {"item_id", "status"/"item_status"} is accepted too.
    """
    out: dict[str, dict] = {}
    for res in submittal_results or []:
        summary = res.get("summary", {}) or {}
        raw = summary.get("item_status")
        if isinstance(raw, str):
            pairs = [(summary.get("item_id"), raw)]
        elif isinstance(raw, dict):
            pairs = list(raw.items())
        else:
            pairs = [(r.get("item_id"), r.get("status") or r.get("item_status")) for r in raw or []]
        for item_id, status in pairs:
            if item_id and status:
                out[item_id] = {"status": status, "finding_ids": []}
        for f in res.get("findings", []):
            iid = f.get("item_id")
            if iid in out and f.get("status") in {"Deviates", "Missing", "Unclear"}:
                out[iid]["finding_ids"].append(f.get("id"))
    return out


def _awards(bid_result: dict | None) -> dict[str, dict]:
    """item_id -> {vendor, quoted_lead_time_weeks} from Bid Leveling."""
    items = ((bid_result or {}).get("summary", {}) or {}).get("award_items", []) or []
    return {a["item_id"]: a for a in items if a.get("item_id")}


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
def assess_item(
    sched: dict,
    po: dict | None,
    as_of: date,
    submittal: dict | None,
    award: dict | None,
    sdf,
    pdf,
    s_src: str,
    p_src: str,
) -> dict:
    A = ASSUMPTIONS
    item_id = sched["item_id"]
    need_by = _date(sched["need_by_date"])
    total_float = _num(sched.get("total_float_days", ""))
    drivers, actions, review, cites = [], [], [], []
    conf = 0.95

    c = _cite(sdf, sched, "need_by_date", s_src)
    if c:
        cites.append(c)
    if need_by is None:
        review.append(f"{item_id}: need-by date missing or unreadable")
        conf = 0.3

    rec = {
        "item_id": item_id,
        "activity_id": sched.get("activity_id") or None,
        "activity": sched.get("name") or None,
        "need_by_date": _iso(need_by),
        "total_float_days": total_float,
        "po_id": None,
        "vendor": None,
        "po_status": None,
        "arrival_range": None,
        "slack_days_range": None,
    }

    # ---- No purchase order -------------------------------------------------
    if po is None:
        drivers.append("No purchase order found for an item the schedule needs")
        review.append(f"{item_id}: scheduled but no PO")
        conf = min(conf, 0.6)
        if award and _num(award.get("quoted_lead_time_weeks")) is not None:
            lt = _num(award["quoted_lead_time_weeks"]) * 7
            likely = as_of + timedelta(days=lt + A["transit_days"])
            slack = (need_by - likely).days if need_by else None
            actions.append(
                f"Issue the PO to the awarded vendor {award.get('vendor')} now: at the quoted "
                f"{award['quoted_lead_time_weeks']} weeks, ordering today lands about "
                f"{likely.isoformat()}" + (f" ({slack:+d} days vs need-by)." if slack is not None else ".")
            )
            rec["arrival_range"] = {
                "optimistic": None,
                "likely": likely.isoformat(),
                "pessimistic": None,
                "basis": "if ordered today at the awarded lead time",
            }
        else:
            actions.append(
                "Confirm whether this item was bought under another PO; if not, start "
                "procurement immediately and get a quoted lead time."
            )
        rec.update(
            risk="High",
            score=70.0,
            drivers=drivers,
            actions=actions,
            review_reasons=review,
            confidence=round(conf, 2),
            citations=cites,
        )
        return rec

    # ---- PO exists -----------------------------------------------------------
    rec.update(po_id=po.get("po_id") or None, vendor=po.get("vendor") or None, po_status=po.get("status") or None)
    status = str(po.get("status", "")).strip().lower()
    for col in ("promised_ship_date", "order_date", "status", "last_update_date"):
        c = _cite(pdf, po, col, p_src)
        if c:
            cites.append(c)

    if status in DELIVERED:
        rec.update(
            risk="Low",
            score=0.0,
            drivers=["Already delivered"],
            actions=[],
            review_reasons=[],
            confidence=0.95,
            citations=cites,
            arrival_range={"optimistic": None, "likely": "delivered", "pessimistic": None},
        )
        return rec

    order = _date(po.get("order_date", ""))
    ship = _date(po.get("promised_ship_date", ""))
    lt_weeks = _num(po.get("quoted_lead_time_weeks", ""))
    lt_days = (lt_weeks or 0) * 7
    last_upd = _date(po.get("last_update_date", ""))

    # Contradictory or missing dates
    if order and ship and ship < order:
        drivers.append(f"Promised ship date {ship} is before the order date {order}")
        review.append(f"{item_id}: contradictory PO dates")
        actions.append(f"Confirm the real ship date with {po.get('vendor')}; PO dates contradict each other.")
        conf = min(conf, 0.3)
        ship = None  # don't trust it; fall back to order + lead time
    if ship is None and (order is None or lt_weeks is None):
        review.append(f"{item_id}: not enough PO data to estimate arrival")
        rec.update(
            risk="Medium",
            score=40.0,
            drivers=drivers or ["Missing PO dates"],
            actions=actions or [f"Get a ship date from {po.get('vendor')}."],
            review_reasons=review,
            confidence=0.3,
            citations=cites,
        )
        return rec

    base_ship = ship or (order + timedelta(days=lt_days))
    optimistic = base_ship + timedelta(days=A["transit_days"])
    likely = optimistic

    # Hand-off: Submittal Compliance
    linked = []
    if submittal and str(submittal["status"]).strip().lower() in RESUBMIT:
        likely += timedelta(days=A["resubmittal_days"])
        drivers.append(
            f"Submittal returned '{submittal['status']}' (+{A['resubmittal_days']} days for a resubmittal cycle)"
        )
        actions.append(
            f"Fast-track the resubmittal with {po.get('vendor')}: agree a turnaround date and pre-review the fixes."
        )
        linked += [fid for fid in submittal["finding_ids"] if fid]
    elif submittal and str(submittal["status"]).strip().lower() == "review":
        drivers.append("Submittal needs human review before release to manufacture")
        review.append(f"{item_id}: submittal status is 'Review'")

    # Hand-off: Bid Leveling (vendor mismatch)
    if award and award.get("vendor") and po.get("vendor") and _vendor_key(award["vendor"]) != _vendor_key(po["vendor"]):
        review.append(f"{item_id}: PO vendor '{po['vendor']}' differs from awarded vendor '{award['vendor']}'")
        drivers.append("PO vendor does not match the bid award")

    # Stale updates
    stale_days = (as_of - last_upd).days if last_upd else None
    if stale_days is None or stale_days > A["stale_after_days"]:
        likely += timedelta(days=A["stale_buffer_days"])
        drivers.append(
            "No vendor update on record"
            if stale_days is None
            else f"Last vendor update {stale_days} days ago (stale, +{A['stale_buffer_days']} days)"
        )
        actions.append(f"Ask {po.get('vendor')} for a dated status update and production slot confirmation.")
        conf = min(conf, 0.8)

    pad = A["transit_days"] if status in SHIPPED else round(lt_days * A["pessimistic_lead_time_pct"])
    pessimistic = likely + timedelta(days=pad)

    rec["arrival_range"] = {
        "optimistic": optimistic.isoformat(),
        "likely": likely.isoformat(),
        "pessimistic": pessimistic.isoformat(),
    }
    score, risk = 0.0, "Low"
    if need_by:
        s_opt, s_lik, s_pes = ((need_by - d).days for d in (optimistic, likely, pessimistic))
        rec["slack_days_range"] = {"optimistic": s_opt, "likely": s_lik, "pessimistic": s_pes}
        if s_lik < 0:
            risk = "High"
            score += 50 + min(30, -s_lik / 2)
            drivers.insert(0, f"Likely arrival {likely} is {-s_lik} days after need-by {need_by}")
            actions.insert(
                0,
                f"Expedite with {po.get('vendor')}: ask for a recovery schedule and a "
                f"premium-freight quote to recover {-s_lik} days.",
            )
            if -s_lik > 30:
                actions.append("Start a search for an equivalent from another manufacturer as a fallback.")
        elif s_pes < 0:
            risk = "Medium"
            score += 25
            drivers.insert(
                0,
                f"Could go either way: arrives {s_lik:+d} days vs need-by at the likely "
                f"date but {s_pes:+d} days in the pessimistic case",
            )
            review.append(f"{item_id}: arrival range straddles the need-by date")
            conf = min(conf, 0.6)
    if total_float is not None and risk != "Low":
        if total_float <= 0:
            score += 15
            drivers.append("On the critical path (zero float): any delay moves the project end date")
            actions.append("Check whether follow-on work can be re-sequenced to start without this item.")
        elif total_float <= 5:
            score += 5
    if any("stale" in d for d in drivers):
        score += 10
        risk = "Medium" if risk == "Low" else risk
    if any("contradict" in r for r in review):
        score += 20
        risk = "Medium" if risk == "Low" else risk

    verified_share = (sum(c.verified for c in cites) / len(cites)) if cites else 0.0
    rec.update(
        risk=risk,
        score=round(score, 1),
        drivers=drivers,
        actions=actions,
        review_reasons=review,
        confidence=round(conf * verified_share, 2),
        citations=cites,
        linked_findings=linked,
    )
    return rec


def _cannot_run(package_id: str, reason: str, t0: float) -> SpecialistResult:
    """Valid envelope that hands the job to a human instead of guessing."""
    return SpecialistResult(
        specialist="delivery_risk",
        package_id=package_id,
        findings=[],
        summary={"ranked_items": [], "assumptions": ASSUMPTIONS, "error": reason},
        confidence=0.0,
        needs_human_review=True,
        review_reasons=[reason],
        meta=RunMeta(model="none (deterministic Python)", latency_s=round(time.time() - t0, 3)),
    )


def run(
    package_id: str,
    schedule_csv: str,
    po_csv: str,
    bid_result: dict | None = None,
    submittal_results: list[dict] | None = None,
    *,
    as_of: str | None = None,
) -> SpecialistResult:
    """as_of (YYYY-MM-DD) fixes "today" so runs are repeatable; defaults to the real date."""
    t0 = time.time()
    today = _date(as_of) if as_of else date.today()
    if today is None:
        return _cannot_run(package_id, f"as_of date '{as_of}' is not YYYY-MM-DD", t0)
    try:
        sdf, pdf = _load_table(schedule_csv), _load_table(po_csv)
    except (OSError, ValueError) as e:
        return _cannot_run(package_id, f"Could not read schedule/PO tables: {e}", t0)
    s_src, p_src = os.path.basename(schedule_csv), os.path.basename(po_csv)

    missing = (REQUIRED_SCHEDULE_COLS - set(sdf.columns)) | (REQUIRED_PO_COLS - set(pdf.columns))
    if missing:
        return _cannot_run(package_id, f"Input tables are missing columns: {sorted(missing)}", t0)
    if "package_id" in sdf.columns:
        sdf = sdf[sdf["package_id"].isin([package_id, ""])]
    if "package_id" in pdf.columns:
        pdf = pdf[pdf["package_id"].isin([package_id, ""])]

    subs, awards = _submittal_status(submittal_results), _awards(bid_result)
    run_review: list[str] = []
    po_by_item: dict[str, dict] = {}
    for po in pdf.to_dict("records"):
        if po["item_id"] in po_by_item:
            run_review.append(f"{po['item_id']}: more than one PO; using row {po_by_item[po['item_id']]['_row']}")
            continue
        po_by_item[po["item_id"]] = po

    items = [
        assess_item(
            s,
            po_by_item.get(s["item_id"]),
            today,
            subs.get(s["item_id"]),
            awards.get(s["item_id"]),
            sdf,
            pdf,
            s_src,
            p_src,
        )
        for s in sdf.to_dict("records")
    ]
    scheduled = set(sdf["item_id"])
    for iid in po_by_item:
        if iid not in scheduled:
            run_review.append(f"{iid}: has a PO but no schedule activity (need-by unknown)")

    rank = {"High": 0, "Medium": 1, "Low": 2}
    items.sort(key=lambda r: (rank[r["risk"]], -r["score"], r["need_by_date"] or "9999"))
    for i, r in enumerate(items, 1):
        r["rank"] = i

    findings = []
    for r in items:
        if r["risk"] == "Low":
            continue
        kind = "no_po" if r["po_id"] is None else "late_item" if r["risk"] == "High" else "at_risk_item"
        findings.append(
            Finding(
                id=f"DR-{r['item_id']}",
                item_id=r["item_id"],
                kind=kind,
                status=f"{r['risk']} risk",
                summary="; ".join(r["drivers"]) or "At risk",
                citations=r["citations"],
                confidence=r["confidence"],
            )
        )

    run_conf = round(min((f.confidence for f in findings), default=0.95), 2)
    reasons = run_review + [x for r in items for x in r["review_reasons"]]
    if run_conf < ASSUMPTIONS["review_threshold"]:
        reasons.append(f"Run confidence {run_conf} is below {ASSUMPTIONS['review_threshold']}")

    ranked = [{k: (v if k != "citations" else [c.model_dump() for c in v]) for k, v in r.items()} for r in items]
    summary = {
        "as_of": today.isoformat(),
        "counts": {lvl: sum(r["risk"] == lvl for r in items) for lvl in rank},
        "top_risks": [r["item_id"] for r in items if r["risk"] == "High"],
        "ranked_items": ranked,
        "assumptions": ASSUMPTIONS,
        "inputs_used": {"bid_leveling": bool(awards), "submittal_compliance": bool(subs)},
    }
    return SpecialistResult(
        specialist="delivery_risk",
        package_id=package_id,
        findings=findings,
        summary=summary,
        confidence=run_conf,
        needs_human_review=bool(reasons),
        review_reasons=reasons,
        meta=RunMeta(model="none (deterministic Python)", latency_s=round(time.time() - t0, 3)),
    )


def _cli() -> None:
    ap = argparse.ArgumentParser(description="Schedule & Delivery Risk specialist")
    ap.add_argument("scenario_dir")
    ap.add_argument("--package", default=None, help="default: package_id from scenario.json")
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default: as_of in scenario.json, else today)")
    ap.add_argument("--bid-result", default=None, help="JSON file from Bid Leveling")
    ap.add_argument("--submittal-results", nargs="*", default=None, help="JSON files from Compliance")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    a = ap.parse_args()

    def load(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    scenario_json = os.path.join(a.scenario_dir, "scenario.json")
    scenario = load(scenario_json) if os.path.exists(scenario_json) else {}
    package = a.package or scenario.get("package_id")
    as_of = a.as_of or scenario.get("as_of")
    res = run(
        package or "UNKNOWN",
        os.path.join(a.scenario_dir, "schedule.csv"),
        os.path.join(a.scenario_dir, "po.csv"),
        load(a.bid_result) if a.bid_result else None,
        [load(p) for p in a.submittal_results] if a.submittal_results else None,
        as_of=as_of,
    )
    if a.json:
        print(res.model_dump_json(indent=2))
        return
    print(
        f"Delivery risk for {res.package_id} as of {res.summary['as_of']}  "
        f"(confidence {res.confidence}, human review: {res.needs_human_review})\n"
    )
    for r in res.summary["ranked_items"]:
        rng = r["arrival_range"] or {}
        sl = r["slack_days_range"] or {}
        print(
            f"{r['rank']:>2}. {r['item_id']:<8} {r['risk']:<6} likely {rng.get('likely')}  "
            f"slack {sl.get('likely', '-')}  conf {r['confidence']}"
        )
        for d in r["drivers"][:2]:
            print(f"      - {d}")
    print("\nReview reasons:")
    for x in res.review_reasons:
        print("  *", x)


if __name__ == "__main__":
    _cli()
