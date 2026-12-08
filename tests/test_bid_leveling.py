"""Bid leveling tests. None of these call the LLM."""

import pytest

from procure.specialists.bid_leveling import (
    BidExtract,
    BidLine,
    BidTerm,
    SpecScopeItem,
    award_reasons,
    check_bid,
    level,
    numbers_in,
    run,
    scope_cite,
)

SCOPE = ["SCP-01", "SCP-02", "SCP-03", "SCP-04", "SCP-05", "SCP-06"]


def bid(vendor, prices, status=None):
    """prices: {scope_id: amount}; any scope id not given is 'Not mentioned' unless status says otherwise."""
    status = status or {}
    lines = {}
    for s in SCOPE:
        if s in prices:
            lines[s] = {"status": "Included", "price": prices[s]}
        else:
            lines[s] = {"status": status.get(s, "Not mentioned"), "price": None}
    return {"vendor": vendor, "lines": lines}


# scenario A numbers (see data/scenario_a/bid_leveling_answer_key.json)
NORTHWIND = bid(
    "Northwind",
    {"SCP-01": 182000, "SCP-02": 96000, "SCP-03": 8500, "SCP-04": 12000, "SCP-06": 14000},
    status={"SCP-05": "Excluded"},
)
PINECREST = bid(
    "Pinecrest",
    {"SCP-01": 188000, "SCP-02": 99000, "SCP-03": 9000, "SCP-04": 11500, "SCP-05": 19500, "SCP-06": 15000},
)
ALDERWOOD = bid(
    "Alderwood",
    {"SCP-01": 191000, "SCP-02": 101000, "SCP-03": 10000, "SCP-04": 13000, "SCP-05": 21000},
)


def test_scenario_a_leveling():
    lv = level([NORTHWIND, PINECREST, ALDERWOOD], SCOPE)
    assert lv["base_totals"] == {"Northwind": 312500, "Pinecrest": 342000, "Alderwood": 336000}
    assert lv["plugs"] == {"Northwind": {"SCP-05": 20250}, "Pinecrest": {}, "Alderwood": {"SCP-06": 14500}}
    assert lv["leveled_totals"] == {"Northwind": 332750, "Pinecrest": 342000, "Alderwood": 350500}
    assert lv["ranking"] == ["Northwind", "Pinecrest", "Alderwood"]
    assert lv["recommended_vendor"] == "Northwind"
    assert lv["gap_pct"] == 2.78
    assert lv["plug_share_pct"] == 6.48


def test_close_bids_go_to_a_person():
    lv = level([NORTHWIND, PINECREST, ALDERWOOD], SCOPE)
    assert any("within 3%" in r for r in lv["review_reasons"])


def test_clear_winner_needs_no_close_bid_review():
    cheap = bid("Cheap", {s: 1000 for s in SCOPE})
    dear = bid("Dear", {s: 2000 for s in SCOPE})
    lv = level([cheap, dear], SCOPE)
    assert lv["recommended_vendor"] == "Cheap" and lv["review_reasons"] == []


def test_large_plugs_go_to_a_person():
    small = bid("Small", {"SCP-01": 100})  # everything else missing, plugged from Full
    full = bid("Full", {s: 1000 for s in SCOPE})
    lv = level([small, full], SCOPE)
    assert lv["recommended_vendor"] == "Small"
    assert any("plugs are" in r for r in lv["review_reasons"])


def test_gap_nobody_prices_is_flagged_not_plugged():
    a = bid("A", {"SCP-01": 100})
    b = bid("B", {"SCP-01": 120})
    lv = level([a, b], ["SCP-01", "SCP-06"])
    assert lv["plugs"] == {"A": {}, "B": {}}
    assert sum("cannot be plugged" in r for r in lv["review_reasons"]) == 2


def test_included_without_price_is_not_plugged():
    a = bid("A", {"SCP-01": 100}, status={})
    a["lines"]["SCP-02"] = {"status": "Included", "price": None}  # "included" with no separate amount
    b = bid("B", {"SCP-01": 120, "SCP-02": 50})
    lv = level([a, b], ["SCP-01", "SCP-02"])
    assert lv["plugs"]["A"] == {} and lv["leveled_totals"]["A"] == 100


def lump_sum(total):
    b = bid("LumpSum", {s: None for s in SCOPE})  # everything "Included", nothing priced by line
    return {**b, "total": total}


def test_lump_sum_bid_is_leveled_on_its_stated_total():
    lv = level([lump_sum(340000.0), PINECREST, NORTHWIND], SCOPE)
    assert lv["leveled_totals"]["LumpSum"] == 340000
    assert lv["recommended_vendor"] == "Northwind"
    assert any("LumpSum" in r and "stated total" in r for r in lv["review_reasons"])


def test_lump_sum_bid_still_gets_plugs_for_excluded_items():
    b = lump_sum(300000.0)
    b["lines"]["SCP-05"] = {"status": "Excluded", "price": None}
    lv = level([b, PINECREST], SCOPE)
    assert lv["leveled_totals"]["LumpSum"] == 319500


@pytest.mark.parametrize("status", ["Included", "Unclear"])
def test_bid_with_no_usable_price_is_never_recommended(status):
    b = lump_sum(None)
    for ln in b["lines"].values():
        ln["status"] = status
    lv = level([b, PINECREST, ALDERWOOD], SCOPE)
    assert lv["recommended_vendor"] == "Pinecrest" and "LumpSum" not in lv["ranking"]
    assert any("left out of the ranking" in r for r in lv["review_reasons"])


def test_no_bid_has_a_price_means_no_award():
    lv = level([lump_sum(None)], SCOPE)
    assert lv["recommended_vendor"] is None and award_reasons(lv, [], {}) == []


def test_unpriced_items_without_a_total_go_to_a_person():
    a = bid("A", {**{s: 1000 for s in SCOPE}, "SCP-01": None})
    lv = level([a, PINECREST], SCOPE)
    assert any("no verified total" in r for r in lv["review_reasons"])


def test_numbers_in_handles_thousands_separators():
    assert {182000.0, 1.0} <= numbers_in("SCP-01 Main switchboard 1 182,000")
    assert 30.0 in numbers_in("held firm for thirty (30) calendar days")


# check_bid: verification rules on a fake two-page bid
PAGES = {
    1: "Acme Power (fictional)\nThis proposal covers the complete scope.\nSCP-01 Main switchboard 182,000\n"
    "SCP-05 Start-up 19,500\nTOTAL BID PRICE 201,500\nQuoted lead time: 16 weeks from purchase order release.",
    2: "5. Field start-up and energization support are to be performed by others and are not included.",
}
SPEC_SCOPE = [
    SpecScopeItem(scope_id="SCP-01", name="Main Switchboard (SWBD-01)", item_id="SWBD-01", page=1, quote="x"),
    SpecScopeItem(scope_id="SCP-05", name="Field Start-Up", page=1, quote="x"),
    SpecScopeItem(scope_id="SCP-06", name="Extended Warranty", page=1, quote="x"),
]


def extract(**kw):
    base = dict(
        vendor="Acme Power (fictional)",
        vendor_page=1,
        vendor_quote="Acme Power (fictional)",
        lines=[
            BidLine(
                scope_id="SCP-01", status="Included", price=182000, page=1, quote="SCP-01 Main switchboard 182,000"
            ),
            BidLine(scope_id="SCP-05", status="Included", price=19500, page=1, quote="SCP-05 Start-up 19,500"),
            BidLine(scope_id="SCP-06", status="Not mentioned"),
        ],
        total_price=201500,
        total_page=1,
        total_quote="TOTAL BID PRICE 201,500",
        lead_time_weeks=16,
        lead_time_page=1,
        lead_time_quote="Quoted lead time: 16 weeks from purchase order release.",
    )
    base.update(kw)
    return BidExtract(**base)


def test_exclusion_note_overrides_priced_line():
    term = BidTerm(
        kind="exclusion",
        summary="Start-up by others",
        scope_id="SCP-05",
        page=2,
        quote="are to be performed by others and are not included",
        confidence=0.9,
    )
    b = check_bid(1, "bid.pdf", extract(terms=[term]), PAGES, SPEC_SCOPE)
    assert b["lines"]["SCP-05"]["status"] == "Excluded"
    assert b["lines"]["SCP-05"]["price"] is None
    assert b["findings"][0].status == "Excluded" and b["findings"][0].citations[0].verified


def test_partial_exclusion_keeps_the_price_and_goes_to_a_person():
    pages = {**PAGES, 2: "Arc flash testing is not included."}
    term = BidTerm(
        kind="exclusion",
        summary="Arc flash testing not included",
        scope_id="SCP-05",
        extent="part",
        page=2,
        quote="Arc flash testing is not included.",
        confidence=0.9,
    )
    b = check_bid(1, "bid.pdf", extract(terms=[term]), pages, SPEC_SCOPE)
    assert b["lines"]["SCP-05"]["status"] == "Included" and b["lines"]["SCP-05"]["price"] == 19500
    assert b["findings"][0].status == "Excluded"
    assert any("part of SCP-05 is excluded" in i for i in b["issues"])


def test_price_not_in_its_quote_is_rejected():
    bad = BidLine(scope_id="SCP-01", status="Included", price=150000, page=1, quote="SCP-01 Main switchboard 182,000")
    b = check_bid(1, "bid.pdf", extract(lines=[bad]), PAGES, SPEC_SCOPE)
    assert b["lines"]["SCP-01"]["status"] == "Unclear" and b["lines"]["SCP-01"]["price"] is None
    assert any("could not be verified" in i for i in b["issues"])


def test_invented_quote_is_not_used():
    fake = BidLine(scope_id="SCP-06", status="Included", price=14000, page=1, quote="Extended warranty 14,000")
    b = check_bid(1, "bid.pdf", extract(lines=[fake]), PAGES, SPEC_SCOPE)
    assert b["lines"]["SCP-06"]["status"] == "Unclear"
    assert b["lines"]["SCP-01"]["status"] == "Not mentioned"  # the model left it out


def test_verified_facts_are_kept():
    b = check_bid(1, "bid.pdf", extract(), PAGES, SPEC_SCOPE)
    assert b["vendor"] == "Acme Power (fictional)" and b["issues"] == []
    assert b["lines"]["SCP-01"]["price"] == 182000
    assert b["total"] == 201500 and b["lead"] == 16


def test_reasons_use_only_computed_numbers():
    lv = level([NORTHWIND, PINECREST, ALDERWOOD], SCOPE)
    bids = [{**x, "lead": 16.0, "findings": []} for x in (NORTHWIND, PINECREST, ALDERWOOD)]
    reasons = award_reasons(lv, bids, {"max_lead_time_weeks": 18.0})
    assert reasons[0].startswith("Northwind has the lowest leveled total, 332,750 USD")
    assert any("SCP-05 (20,250 USD)" in r for r in reasons)
    assert any("within the spec's 18-week limit" in r for r in reasons)
    assert 3 <= len(reasons) <= 5


@pytest.mark.parametrize("bids", [["a.pdf", "b.pdf"], []])
def test_bad_input_goes_to_a_person_without_calling_the_model(bids):
    res = run("PKG", "missing-spec.pdf", bids)
    assert res.needs_human_review and res.confidence == 0.0
    assert {"recommended_vendor", "award_items"} <= res.summary.keys()


def test_scope_cite_falls_back_to_the_line_with_the_scope_id():
    pages = {1: "Scope ID Item\nSCP-04 Freight, Rigging and FOB Destination delivery\nUnloading crane unloading"}
    wrapped = SpecScopeItem(scope_id="SCP-04", name="Freight", page=1, quote="SCP-04 Freight, Rigging and Unloading")
    c = scope_cite("spec.pdf", pages, wrapped)
    assert c.verified and c.quote.startswith("SCP-04 Freight")
    invented = SpecScopeItem(scope_id="SCP-09", name="Spare parts", page=1, quote="SCP-09 Spare parts")
    assert scope_cite("spec.pdf", pages, invented) is None
