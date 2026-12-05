"""Fast tests for Delivery Risk. No LLM calls, no network, no secrets."""

from procure.specialists.delivery_risk import run

PKG = "PKG-ELEC-01"
SCHED, PO, AS_OF = "data/scenario_a/schedule.csv", "data/scenario_a/po.csv", "2026-12-06"


def _items(res):
    return {r["item_id"]: r for r in res.summary["ranked_items"]}


def _compliance(item_id, status, findings=()):
    # same shape as submittal_compliance.run(...).model_dump()
    return {
        "specialist": "submittal_compliance",
        "summary": {"item_id": item_id, "item_status": status},
        "findings": list(findings),
    }


def test_planted_late_items_rank_top():
    res = run(PKG, SCHED, PO, as_of=AS_OF)
    top3 = [r["item_id"] for r in res.summary["ranked_items"][:3]]
    assert set(top3) == {"GEN-01", "XFMR-01", "ATS-01"}
    assert res.summary["counts"]["High"] == 3


def test_no_po_contradiction_and_stale_are_flagged():
    res = run(PKG, SCHED, PO, as_of=AS_OF)
    it = _items(res)
    assert it["ATS-01"]["po_id"] is None and it["ATS-01"]["risk"] == "High"
    assert any("contradictory" in r for r in it["SWBD-02"]["review_reasons"])
    assert any("stale" in d for d in it["UPS-01"]["drivers"])
    assert res.needs_human_review


def test_delivered_and_comfortable_items_are_low():
    it = _items(run(PKG, SCHED, PO, as_of=AS_OF))
    for iid in ("GND-01", "PNL-01", "CT-01", "CBL-01", "BUS-01", "PDU-01", "SWBD-03"):
        assert it[iid]["risk"] == "Low", iid


def test_every_finding_has_verified_citations():
    res = run(PKG, SCHED, PO, as_of=AS_OF)
    assert res.findings
    for f in res.findings:
        assert f.citations, f.id
        assert all(c.verified for c in f.citations), f.id


def test_compliance_handoff_moves_swbd01_to_high():
    before = _items(run(PKG, SCHED, PO, as_of=AS_OF))["SWBD-01"]
    sub = _compliance("SWBD-01", "Revise and resubmit", [{"id": "REQ-2.3", "item_id": "SWBD-01", "status": "Deviates"}])
    after = _items(run(PKG, SCHED, PO, submittal_results=[sub], as_of=AS_OF))["SWBD-01"]
    assert before["risk"] == "Medium" and after["risk"] == "High"
    assert after["slack_days_range"]["likely"] == before["slack_days_range"]["likely"] - 21
    assert "REQ-2.3" in after["linked_findings"]


def test_compliance_item_status_as_dict_also_works():
    sub = {"summary": {"item_status": {"SWBD-01": "Revise and resubmit"}}, "findings": []}
    it = _items(run(PKG, SCHED, PO, submittal_results=[sub], as_of=AS_OF))["SWBD-01"]
    assert it["risk"] == "High"


def test_approved_submittal_changes_nothing():
    before = _items(run(PKG, SCHED, PO, as_of=AS_OF))["SWBD-01"]
    after = _items(run(PKG, SCHED, PO, submittal_results=[_compliance("SWBD-01", "Approve")], as_of=AS_OF))
    assert after["SWBD-01"]["arrival_range"] == before["arrival_range"]


def test_bid_award_gives_no_po_item_an_if_ordered_today_date():
    bid = {
        "summary": {
            "award_items": [{"item_id": "ATS-01", "vendor": "Kestrel Power Systems", "quoted_lead_time_weeks": 16}]
        }
    }
    it = _items(run(PKG, SCHED, PO, bid_result=bid, as_of=AS_OF))["ATS-01"]
    assert it["arrival_range"]["likely"] == "2027-04-04"  # 2026-12-06 + 112 + 7 days
    assert "Issue the PO" in it["actions"][0]


def test_awarded_vendor_matches_po_vendor_without_fictional_tag():
    # bid leveling writes "Harborline Electrical Supply"; po.csv adds "(fictional)"
    bid = {
        "summary": {
            "award_items": [
                {"item_id": f"SWBD-0{i}", "vendor": "Harborline Electrical Supply", "quoted_lead_time_weeks": 22}
                for i in (1, 2, 3)
            ]
        }
    }
    it = _items(run(PKG, SCHED, PO, bid_result=bid, as_of=AS_OF))
    for iid in ("SWBD-01", "SWBD-02", "SWBD-03"):
        assert not any("differs from awarded vendor" in r for r in it[iid]["review_reasons"]), iid


def test_vendor_mismatch_needs_review():
    bid = {
        "summary": {
            "award_items": [
                {"item_id": "SWBD-01", "vendor": "Some Other Vendor (fictional)", "quoted_lead_time_weeks": 22}
            ]
        }
    }
    res = run(PKG, SCHED, PO, bid_result=bid, as_of=AS_OF)
    assert any("differs from awarded vendor" in r for r in _items(res)["SWBD-01"]["review_reasons"])
    assert res.needs_human_review


def test_missing_files_hand_off_to_human_instead_of_crashing():
    res = run(PKG, "nope/schedule.csv", "nope/po.csv", as_of=AS_OF)
    assert res.needs_human_review and res.confidence == 0.0
    assert res.summary["ranked_items"] == [] and "assumptions" in res.summary


def test_output_is_valid_envelope_json():
    res = run(PKG, SCHED, PO, as_of=AS_OF)
    j = res.model_dump()
    assert j["specialist"] == "delivery_risk" and j["schema_version"] == "1.0"
    assert {"ranked_items", "assumptions"} <= j["summary"].keys()
    assert j["meta"]["est_cost_usd"] == 0.0
