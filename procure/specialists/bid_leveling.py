"""Bid leveling specialist (P2).

Lines up two or more bids for one package on the spec's scope, catches exclusions and
conditions, adds labelled plug costs for gaps, and recommends an award.

The LLM only reads: it lists the spec's scope items and terms, then reads each bid against
that list, quoting the page for everything it reports. Python does the rest: it verifies every
quote, keeps a price only if its quote verifies and contains that number, and computes plugs,
leveled totals, the ranking and the review triggers. The award reasons are built from those
computed numbers, so they cannot say anything the documents don't.

summary handoff keys (read through procure/common/handoff.py):
    recommended_vendor  str | None
    award_items         list of AwardItem dicts (item_id, vendor, quoted_lead_time_weeks, citation)
also: scope_items, spec_terms, matrix, base_totals, plugs, leveled_totals, ranking,
      quoted_lead_times, reasons
"""

import re
import statistics
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from procure.common.citations import verify_pdf
from procure.common.confidence import finding_confidence, needs_review, run_confidence
from procure.common.docs import load_pdf, pdf_for_prompt
from procure.common.extract import Item, to_findings
from procure.common.llm import MODEL, ask_json
from procure.common.schemas import AwardItem, Citation, Finding, RunMeta, SpecialistResult

IS_STUB = False

CLOSE_BIDS_PCT = 3.0  # top two leveled totals closer than this: a person decides
PLUG_SHARE_PCT = 10.0  # plugs above this share of the recommended base bid: a person decides
TOTAL_MISMATCH_PCT = 0.5  # stated bid total vs the sum of its priced lines
REVIEW_MODEL_CONF = 0.9  # confidence we give our own deterministic findings, before citation scaling


# --------------------------------------------------------------------------- LLM output shapes


class SpecScopeItem(BaseModel):
    scope_id: str
    name: str
    item_id: str | None = None
    page: int
    quote: str


class SpecTerms(BaseModel):
    scope_items: list[SpecScopeItem]
    min_price_validity_days: int | None = None
    validity_page: int | None = None
    validity_quote: str = ""
    max_lead_time_weeks: float | None = None
    lead_time_page: int | None = None
    lead_time_quote: str = ""


class BidLine(BaseModel):
    scope_id: str
    status: Literal["Included", "Excluded", "Not mentioned"]
    price: float | None = None
    page: int | None = None
    quote: str = ""


class BidTerm(BaseModel):
    kind: Literal["exclusion", "condition"]
    summary: str
    scope_id: str | None = None
    extent: Literal["whole", "part"] = "whole"  # does an exclusion remove the whole scope item or part of it?
    page: int
    quote: str
    confidence: float = Field(ge=0, le=1)


class BidExtract(BaseModel):
    vendor: str | None = None
    vendor_page: int | None = None
    vendor_quote: str = ""
    lines: list[BidLine] = []
    total_price: float | None = None
    total_page: int | None = None
    total_quote: str = ""
    lead_time_weeks: float | None = None
    lead_time_page: int | None = None
    lead_time_quote: str = ""
    price_validity_days: int | None = None
    validity_page: int | None = None
    validity_quote: str = ""
    terms: list[BidTerm] = []


SPEC_SYSTEM = """You are a senior construction estimator reading a project specification.
Use only the document text you are given. Pages are marked [[PAGE n]].
List every scope item that bidders must price, using the specification's own scope IDs and names.
item_id is the equipment tag a scope item covers (for example SWBD-01) if the spec names one, else null.
Also give the minimum price validity in days and the latest delivery in weeks, if the spec states them.
For every value give the page number and a quote copied exactly from that page (25 words max).
For a scope item, quote only its scope ID and name as printed on one line, for example "SCP-01 Main Switchboard":
table cells often wrap, and a longer quote can run across rows.
If the spec does not state something, return null. Never invent anything."""

BID_SYSTEM = """You are a senior construction estimator leveling bids.
Use only the bid text you are given. Pages are marked [[PAGE n]].
For every scope item in the list you are given, return exactly one line with that scope_id:
- "Included": the bid offers it, with its own price or explicitly as included.
- "Excluded": the bid says anywhere, including notes, footnotes and clarifications, that it is excluded,
  by others or not included. Use this only when the whole scope item is excluded. If only part of it is,
  such as permits within a freight item, the line stays "Included" with its price and the missing part is
  listed under terms. A specific note overrides a general claim such as "covers the complete scope".
- "Not mentioned": the bid says nothing about it. Use page null and an empty quote.
price is the amount the bid states for that scope item alone, as a plain number, or null if none is stated.
When a line has a price, its quote must contain that amount exactly as printed, so quote the whole price row,
for example "SCP-01 Main switchboard SWBD-01, 2000 A ... 125,000". Do the same for the total bid price.
Also give the vendor name exactly as written, the total bid price, the quoted lead time in weeks and the
price validity in days.
terms: every exclusion, and every condition that restricts the price or the scope or falls short of the
spec's commercial requirements you are given: price validity shorter than required, escalation or surcharge
clauses, work by others, assumptions or qualifications that shift cost or risk to the buyer.
Do not list terms that meet the requirements or do not change price or scope, such as a validity period at
or above the minimum, currency, payment schedule, shipping method or change-order wording.
For an exclusion, give the scope_id it belongs to and its extent: "whole" if the bid leaves out that entire
scope item, "part" if the bid still supplies the item but leaves out a piece of it.
For every value give the page number and a quote copied exactly from that page (25 words max).
If something is not in the bid, return null. Never invent vendors, prices or terms."""


# --------------------------------------------------------------------------- helpers


def _usd(x: float) -> str:
    return f"{x:,.0f} USD"


def _cite(path: str, pages: dict[int, str], page: int | None, quote: str) -> Citation | None:
    if not page or not quote.strip():
        return None
    return verify_pdf(Citation(source_file=path, page=page, quote=quote), pages)


def _ok(c: Citation | None) -> bool:
    return c is not None and c.verified


def scope_cite(path: str, pages: dict[int, str], s: SpecScopeItem) -> Citation | None:
    """The model's quote, or else the cited page's line that starts with the scope ID.

    Spec scope tables wrap item names across rows, so the full name often is not one string in the
    extracted text. The fallback quote is still copied from the page, so it can only point at real text.
    """
    c = _cite(path, pages, s.page, s.quote)
    if _ok(c):
        return c
    line = next((ln.strip() for ln in pages.get(s.page, "").splitlines() if ln.strip().startswith(s.scope_id)), "")
    return _cite(path, pages, s.page, line)


def numbers_in(text: str) -> set[float]:
    """Every number written in text, with thousands separators removed: '182,000' -> 182000.0."""
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def _backed(value: float | None, c: Citation | None) -> bool:
    """True when the citation was found in the source and actually contains this number."""
    return value is not None and _ok(c) and float(value) in numbers_in(c.quote)


def _add_meta(total: dict, meta: dict) -> None:
    for k in ("latency_s", "input_tokens", "output_tokens", "est_cost_usd"):
        total[k] = total.get(k, 0) + meta.get(k, 0)


def _fallback(package_id: str, reason: str, meta: dict | None = None) -> SpecialistResult:
    meta = meta or {}
    return SpecialistResult(
        specialist="bid_leveling",
        package_id=package_id,
        summary={"recommended_vendor": None, "award_items": []},
        confidence=0.0,
        needs_human_review=True,
        review_reasons=[reason],
        meta=RunMeta(
            model=MODEL or "none",
            latency_s=round(meta.get("latency_s", 0.0), 2),
            input_tokens=meta.get("input_tokens", 0),
            output_tokens=meta.get("output_tokens", 0),
            est_cost_usd=round(meta.get("est_cost_usd", 0.0), 5),
        ),
    )


# --------------------------------------------------------------------------- reading (LLM)


def read_spec(spec_pdf: str) -> tuple[SpecTerms, dict[int, str], dict]:
    pages = load_pdf(spec_pdf)
    prompt = f"SPECIFICATION ({Path(spec_pdf).name}):\n{pdf_for_prompt(pages)}"
    terms, meta = ask_json(SPEC_SYSTEM, prompt, SpecTerms)
    return terms, pages, meta


def read_bid(
    bid_pdf: str, scope: list[SpecScopeItem], spec_terms: dict | None = None
) -> tuple[BidExtract, dict[int, str], dict]:
    pages = load_pdf(bid_pdf)
    scope_list = "\n".join(f"- {s.scope_id}: {s.name}" for s in scope)
    spec_terms = spec_terms or {}
    reqs = []
    if spec_terms.get("min_price_validity_days") is not None:
        reqs.append(f"- prices must be held for at least {spec_terms['min_price_validity_days']} days")
    if spec_terms.get("max_lead_time_weeks") is not None:
        reqs.append(f"- delivery within {spec_terms['max_lead_time_weeks']:g} weeks")
    req_text = "\n".join(reqs) or "- none stated"
    prompt = (
        f"SCOPE ITEMS TO CHECK:\n{scope_list}\n\nSPEC COMMERCIAL REQUIREMENTS:\n{req_text}\n\n"
        f"BID ({Path(bid_pdf).name}):\n{pdf_for_prompt(pages)}"
    )
    extract, meta = ask_json(BID_SYSTEM, prompt, BidExtract)
    return extract, pages, meta


# --------------------------------------------------------------------------- checking (Python)


def check_bid(n: int, path: str, ext: BidExtract, pages: dict[int, str], scope: list[SpecScopeItem]) -> dict:
    """Turn one bid's raw extraction into verified facts. Anything we can't verify is not used as fact."""
    issues: list[str] = []
    item_of = {s.scope_id: s.item_id for s in scope}

    vendor_cite = _cite(path, pages, ext.vendor_page, ext.vendor_quote)
    vendor = (ext.vendor or "").strip()
    if not vendor or not _ok(vendor_cite):
        issues.append(f"{Path(path).name}: vendor name could not be verified in the bid")
        vendor = vendor or Path(path).stem

    # exclusions and conditions, verified through P1's shared helper
    term_items = {"exclusion": [], "condition": []}
    for t in ext.terms:
        status = "Excluded" if t.kind == "exclusion" else "Condition"
        term_items[t.kind].append(
            Item(
                summary=f"{vendor}: {t.summary}",
                status=status,
                item_id=item_of.get(t.scope_id or ""),
                page=t.page,
                quote=t.quote,
                confidence=t.confidence,
            )
        )
    findings = to_findings(term_items["exclusion"], path, pages, "exclusion", f"BID{n}-EXCL")
    findings += to_findings(term_items["condition"], path, pages, "condition", f"BID{n}-COND")
    excluded = [t for t, f in zip(ext.terms, findings_in_order(ext.terms, findings)) if f and f.status == "Excluded"]
    excluded_by_term = {t.scope_id for t in excluded if t.extent == "whole"}

    raw = {line.scope_id: line for line in ext.lines}
    lines = {}
    for s in scope:
        line = raw.get(s.scope_id) or BidLine(scope_id=s.scope_id, status="Not mentioned")
        cite = _cite(path, pages, line.page, line.quote)
        status, price = line.status, None
        if status in ("Included", "Excluded") and not _ok(cite):
            issues.append(f"{vendor}: {s.scope_id} marked {status} but its quote was not found in the bid")
            status = "Unclear"
        if s.scope_id in excluded_by_term:
            status = "Excluded"  # a verified note excluding the whole item beats a priced line or a general claim
        if status == "Included" and line.price is not None:
            if _backed(line.price, cite):
                price = float(line.price)
            else:
                issues.append(f"{vendor}: price for {s.scope_id} could not be verified in the bid")
                status = "Unclear"
        lines[s.scope_id] = {"status": status, "price": price, "citation": cite if _ok(cite) else None}

    for t in excluded:  # a partly excluded item keeps its price, but we can't price the missing part
        if t.extent == "part" and lines.get(t.scope_id, {}).get("status") == "Included":
            issues.append(f"{vendor}: part of {t.scope_id} is excluded and not costed ({t.summary})")

    total_cite = _cite(path, pages, ext.total_page, ext.total_quote)
    lead_cite = _cite(path, pages, ext.lead_time_page, ext.lead_time_quote)
    validity_cite = _cite(path, pages, ext.validity_page, ext.validity_quote)
    return {
        "n": n,
        "file": path,
        "vendor": vendor,
        "lines": lines,
        "total": float(ext.total_price) if _backed(ext.total_price, total_cite) else None,
        "total_cite": total_cite if _ok(total_cite) else None,
        "lead": float(ext.lead_time_weeks) if _backed(ext.lead_time_weeks, lead_cite) else None,
        "lead_cite": lead_cite if _ok(lead_cite) else None,
        "validity": ext.price_validity_days if _backed(ext.price_validity_days, validity_cite) else None,
        "validity_cite": validity_cite if _ok(validity_cite) else None,
        "findings": findings,
        "issues": issues,
    }


def findings_in_order(terms: list[BidTerm], findings: list[Finding]) -> list[Finding | None]:
    """to_findings groups exclusions before conditions; map each term back to its finding."""
    excl = iter(f for f in findings if f.kind == "exclusion")
    cond = iter(f for f in findings if f.kind == "condition")
    return [next(excl, None) if t.kind == "exclusion" else next(cond, None) for t in terms]


# --------------------------------------------------------------------------- leveling (pure Python)


def level(bids: list[dict], scope_ids: list[str]) -> dict:
    """Plugs, leveled totals, ranking and review triggers. No LLM, no I/O: fully testable.

    Each bid: {"vendor": str, "lines": {scope_id: {"status": str, "price": float | None}}}, plus an
    optional "total", the bid's verified stated total.
    A line counts only when status is "Included"; an included line with price None is included at
    no separate cost, unless the stated total is higher than the priced lines: then the stated total is the
    base (a lump-sum bid). A bid with no usable price at all is not ranked. Any other
    line gets a plug: the median of the other bids' prices for that item.
    """
    base, plugs, leveled, reasons = {}, {}, {}, []
    for b in bids:
        v = b["vendor"]
        base[v] = sum(ln["price"] or 0.0 for ln in b["lines"].values() if ln["status"] == "Included")
        plugs[v] = {}
        unpriced = [s for s, ln in b["lines"].items() if ln["status"] == "Included" and ln["price"] is None]
        stated = b.get("total")
        if unpriced and stated is not None and stated > base[v]:
            base[v] = stated
            reasons.append(
                f"{v}: {', '.join(unpriced)} included with no separate price, so its stated total "
                f"{_usd(stated)} was used; check what it covers"
            )
        elif unpriced and stated is None and base[v] > 0:
            reasons.append(
                f"{v}: {', '.join(unpriced)} included with no separate price and no verified total to check against"
            )
        if base[v] <= 0:
            reasons.append(f"{v}: no verified price found in the bid, so it was left out of the ranking")
            continue
        for s in scope_ids:
            mine = b["lines"].get(s, {"status": "Not mentioned"})
            if mine["status"] == "Included":
                continue
            others = [
                o["lines"][s]["price"]
                for o in bids
                if o is not b and o["lines"].get(s, {}).get("status") == "Included" and o["lines"][s].get("price")
            ]
            if others:
                plugs[v][s] = float(statistics.median(others))
            else:
                reasons.append(f"{v}: {s} is {mine['status']} and no other bid prices it, so it cannot be plugged")
        leveled[v] = base[v] + sum(plugs[v].values())

    ranking = sorted(leveled, key=leveled.get)
    rec = ranking[0] if ranking else None
    gap_pct = plug_share_pct = None
    if len(ranking) >= 2 and leveled[ranking[0]] > 0:
        gap_pct = round((leveled[ranking[1]] - leveled[ranking[0]]) / leveled[ranking[0]] * 100, 2)
        if gap_pct < CLOSE_BIDS_PCT:
            reasons.append(f"top two leveled totals are within {CLOSE_BIDS_PCT:g}% ({gap_pct}%)")
    if rec and base[rec] > 0:
        plug_share_pct = round(sum(plugs[rec].values()) / base[rec] * 100, 2)
        if plug_share_pct > PLUG_SHARE_PCT:
            reasons.append(f"plugs are {plug_share_pct}% of the recommended bid (over {PLUG_SHARE_PCT:g}%)")
    return {
        "base_totals": base,
        "plugs": plugs,
        "leveled_totals": leveled,
        "ranking": ranking,
        "recommended_vendor": rec,
        "gap_pct": gap_pct,
        "plug_share_pct": plug_share_pct,
        "review_reasons": reasons,
    }


def award_reasons(lv: dict, bids: list[dict], spec: dict) -> list[str]:
    """3-5 plain reasons, built only from computed numbers and verified findings."""
    rec = lv["recommended_vendor"]
    if not rec:
        return []
    by_vendor = {b["vendor"]: b for b in bids}
    total = lv["leveled_totals"][rec]
    out = []
    if len(lv["ranking"]) >= 2:
        second = lv["ranking"][1]
        out.append(
            f"{rec} has the lowest leveled total, {_usd(total)}, {lv['gap_pct']}% below {second} "
            f"at {_usd(lv['leveled_totals'][second])}."
        )
    else:
        out.append(f"{rec} is the only bid that could be leveled, at {_usd(total)}.")
    if lv["plugs"][rec]:
        parts = ", ".join(f"{s} ({_usd(x)})" for s, x in lv["plugs"][rec].items())
        out.append(
            f"Its total includes plug costs for {parts}, set at the median of the other bids' prices. "
            "These are estimates, not quotes."
        )
    lead, limit = by_vendor[rec]["lead"], spec.get("max_lead_time_weeks")
    if lead is not None:
        if limit is not None:
            verdict = "within" if lead <= limit else "beyond"
            out.append(f"Quoted lead time is {lead:g} weeks, {verdict} the spec's {limit:g}-week limit.")
        else:
            out.append(f"Quoted lead time is {lead:g} weeks.")
    open_items = [f for f in by_vendor[rec]["findings"] if f.status in ("Excluded", "Condition")]
    if open_items:
        out.append(f"{len(open_items)} exclusion(s) or condition(s) in its bid must be cleared before award.")
    others = [f"{v} {_usd(lv['leveled_totals'][v])}" for v in lv["ranking"][1:]]
    if others:
        out.append("Other leveled totals: " + "; ".join(others) + ".")
    return out[:5]


# --------------------------------------------------------------------------- run


def run(package_id: str, spec_pdf: str, bid_pdfs: list[str]) -> SpecialistResult:
    missing = [p for p in [spec_pdf, *bid_pdfs] if not Path(p).is_file()]
    if missing:
        return _fallback(package_id, f"input file(s) not found: {', '.join(missing)}")
    if len(bid_pdfs) < 2:
        return _fallback(package_id, "need at least two bids to level")

    meta: dict = {}
    t0 = time.time()
    try:
        return _run(package_id, spec_pdf, bid_pdfs, meta, t0)
    except Exception as e:  # noqa: BLE001 -- any failure must reach a person, not crash the pipeline
        meta["latency_s"] = time.time() - t0
        return _fallback(package_id, f"bid leveling failed: {type(e).__name__}: {e}", meta)


def _run(package_id: str, spec_pdf: str, bid_pdfs: list[str], meta: dict, t0: float) -> SpecialistResult:
    spec, spec_pages, m = read_spec(spec_pdf)
    _add_meta(meta, m)
    scope = []
    for s in spec.scope_items:  # only scope items we can find in the spec are used
        if _ok(scope_cite(spec_pdf, spec_pages, s)) and s.scope_id not in {x.scope_id for x in scope}:
            scope.append(s)
    if not scope:
        meta["latency_s"] = time.time() - t0
        return _fallback(package_id, "no verifiable scope items found in the spec", meta)
    scope_cites = {s.scope_id: scope_cite(spec_pdf, spec_pages, s) for s in scope}

    lead_limit_cite = _cite(spec_pdf, spec_pages, spec.lead_time_page, spec.lead_time_quote)
    validity_min_cite = _cite(spec_pdf, spec_pages, spec.validity_page, spec.validity_quote)
    spec_terms = {
        "max_lead_time_weeks": spec.max_lead_time_weeks if _backed(spec.max_lead_time_weeks, lead_limit_cite) else None,
        "min_price_validity_days": (
            spec.min_price_validity_days if _backed(spec.min_price_validity_days, validity_min_cite) else None
        ),
    }

    bids = []
    for n, path in enumerate(bid_pdfs, start=1):
        ext, pages, m = read_bid(path, scope, spec_terms)
        _add_meta(meta, m)
        bids.append(check_bid(n, path, ext, pages, scope))
    seen: dict[str, int] = {}
    for b in bids:  # two bids from the same vendor name must not overwrite each other
        seen[b["vendor"]] = seen.get(b["vendor"], 0) + 1
        if seen[b["vendor"]] > 1:
            b["vendor"] = f"{b['vendor']} [{Path(b['file']).name}]"

    scope_ids = [s.scope_id for s in scope]
    item_of = {s.scope_id: s.item_id for s in scope}
    lv = level(bids, scope_ids)
    findings: list[Finding] = []
    review = list(lv["review_reasons"])

    for b in bids:
        v, n = b["vendor"], b["n"]
        findings += b["findings"]
        review += b["issues"]
        for s in scope_ids:
            if b["lines"][s]["status"] == "Not mentioned":
                cites = [scope_cites[s]]
                findings.append(
                    Finding(
                        id=f"BID{n}-MISS-{s}",
                        item_id=item_of.get(s),
                        kind="missing_scope_item",
                        status="Not mentioned",
                        summary=f"{v}: required scope item {s} is not mentioned anywhere in the bid",
                        citations=cites,
                        confidence=finding_confidence(REVIEW_MODEL_CONF, cites),
                    )
                )
        for s, amount in lv["plugs"][v].items():
            cites = [
                o["lines"][s]["citation"]
                for o in bids
                if o is not b and o["lines"][s]["status"] == "Included" and o["lines"][s]["price"]
            ]
            findings.append(
                Finding(
                    id=f"BID{n}-PLUG-{s}",
                    item_id=item_of.get(s),
                    kind="plug",
                    status="Assumption",
                    summary=(
                        f"{v}: plug of {_usd(amount)} added for {s} ({b['lines'][s]['status']}), "
                        "the median of the other bids' prices"
                    ),
                    citations=cites,
                    confidence=finding_confidence(REVIEW_MODEL_CONF, cites),
                )
            )
        limit = spec_terms["max_lead_time_weeks"]
        if b["lead"] is not None and limit is not None and b["lead"] > limit:
            cites = [b["lead_cite"], lead_limit_cite]
            findings.append(
                Finding(
                    id=f"BID{n}-LEAD",
                    kind="lead_time",
                    status="Exceeds spec",
                    summary=f"{v}: quoted lead time {b['lead']:g} weeks exceeds the spec's {limit:g}-week limit",
                    citations=cites,
                    confidence=finding_confidence(REVIEW_MODEL_CONF, cites),
                )
            )
        floor = spec_terms["min_price_validity_days"]
        if b["validity"] is not None and floor is not None and b["validity"] < floor:
            cites = [b["validity_cite"], validity_min_cite]
            findings.append(
                Finding(
                    id=f"BID{n}-VALID",
                    kind="condition",
                    status="Below spec",
                    summary=f"{v}: price valid for {b['validity']} days, below the spec's {floor}-day minimum",
                    citations=cites,
                    confidence=finding_confidence(REVIEW_MODEL_CONF, cites),
                )
            )
        if b["total"] is not None and lv["base_totals"][v] and b["total"] > 0:
            diff = abs(b["total"] - lv["base_totals"][v]) / b["total"] * 100
            if diff > TOTAL_MISMATCH_PCT:
                review.append(
                    f"{v}: stated total {_usd(b['total'])} differs from the sum of priced lines "
                    f"{_usd(lv['base_totals'][v])}"
                )

    rec = lv["recommended_vendor"]
    rec_bid = next((b for b in bids if b["vendor"] == rec), None)
    reasons = award_reasons(lv, bids, spec_terms)
    award_items: list[dict] = []
    if rec_bid:
        if rec_bid["lead"] is None:
            review.append(f"{rec}: quoted lead time could not be verified, so Delivery Risk gets none")
        cites = [c for c in [rec_bid["total_cite"]] if c]
        findings.append(
            Finding(
                id="AWARD",
                kind="recommendation",
                status="Recommended",
                summary=reasons[0] if reasons else f"Recommend award to {rec}",
                citations=cites,
                confidence=finding_confidence(REVIEW_MODEL_CONF, cites),
            )
        )
        for item_id in dict.fromkeys(s.item_id for s in scope if s.item_id):
            award_items.append(
                AwardItem(
                    item_id=item_id,
                    vendor=rec,
                    quoted_lead_time_weeks=rec_bid["lead"],
                    citation=rec_bid["lead_cite"],
                ).model_dump()
            )

    conf = run_confidence(findings)
    flag, review = needs_review(conf, review)
    meta["latency_s"] = time.time() - t0
    return SpecialistResult(
        specialist="bid_leveling",
        package_id=package_id,
        findings=findings,
        summary={
            "recommended_vendor": rec,
            "award_items": award_items,
            "scope_items": [{"scope_id": s.scope_id, "name": s.name, "item_id": s.item_id} for s in scope],
            "spec_terms": spec_terms,
            "matrix": {b["vendor"]: {s: b["lines"][s]["status"] for s in scope_ids} for b in bids},
            "base_totals": lv["base_totals"],
            "plugs": lv["plugs"],
            "leveled_totals": lv["leveled_totals"],
            "ranking": lv["ranking"],
            "gap_pct": lv["gap_pct"],
            "plug_share_pct": lv["plug_share_pct"],
            "quoted_lead_times": {b["vendor"]: b["lead"] for b in bids},
            "reasons": reasons,
        },
        confidence=conf,
        needs_human_review=flag,
        review_reasons=review,
        meta=RunMeta(
            model=MODEL or "none",
            latency_s=round(meta.get("latency_s", 0.0), 2),
            input_tokens=meta.get("input_tokens", 0),
            output_tokens=meta.get("output_tokens", 0),
            est_cost_usd=round(meta.get("est_cost_usd", 0.0), 5),
        ),
    )
