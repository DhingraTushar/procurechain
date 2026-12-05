import pandas as pd

from procure.common.citations import verify_pdf, verify_row
from procure.common.confidence import finding_confidence, needs_review, run_confidence
from procure.common.extract import Item, to_findings
from procure.common.schemas import Citation, Finding

PAGES = {
    1: "SECTION 26 24 13\nSwitchboards shall be rated 65 kA\nshort-circuit current.",
    2: "Exclusions: rigging and offloading are\nnot included in this proposal.",
}


def cite(quote, page=2):
    return Citation(source_file="bid.pdf", page=page, quote=quote)


def test_quote_across_line_break():
    assert verify_pdf(cite("rigging and offloading are not included"), PAGES).verified


def test_made_up_quote():
    assert not verify_pdf(cite("start-up services included at no cost"), PAGES).verified


def test_right_quote_wrong_page():
    assert not verify_pdf(cite("rigging and offloading are not included", page=1), PAGES).verified


def test_row_citation():
    df = pd.DataFrame({"item_id": ["GEN-01", "SWBD-01"], "vendor": ["A", "B"]})
    df["_row"] = [2, 3]
    good = Citation(source_file="po.csv", row=3, quote="SWBD-01")
    wrong_row = Citation(source_file="po.csv", row=2, quote="SWBD-01")
    assert verify_row(good, df).verified
    assert not verify_row(wrong_row, df).verified


def test_confidence_scaled_by_verified_share():
    ok = Citation(source_file="a", quote="x", verified=True)
    bad = Citation(source_file="a", quote="y")
    assert finding_confidence(0.9, [ok]) == 0.9
    assert finding_confidence(0.9, [ok, bad]) == 0.45
    assert finding_confidence(0.9, []) == 0.0


def test_review_flag():
    assert needs_review(0.95) == (False, [])
    flag, reasons = needs_review(0.5, ["top two bids within 3%"])
    assert flag and len(reasons) == 2
    f = Finding(id="X", kind="k", status="s", summary="s", confidence=0.4)
    assert run_confidence([f]) == 0.4


def test_invented_item_downgraded():
    items = [
        Item(
            summary="Rigging excluded",
            status="Excluded",
            page=2,
            quote="rigging and offloading are not included",
            confidence=0.9,
        ),
        Item(
            summary="Start-up excluded",
            status="Excluded",
            page=2,
            quote="start-up services are excluded",
            confidence=0.9,
        ),
    ]
    real, fake = to_findings(items, "bid.pdf", PAGES, "exclusion", "EXCL")
    assert real.status == "Excluded" and real.confidence == 0.9 and real.id == "EXCL-01"
    assert fake.status == "Unclear" and fake.confidence == 0.0
