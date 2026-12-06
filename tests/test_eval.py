from eval.run_eval import score

GOLD = {
    "bid_leveling": {
        "recommended_vendor": "Pinecrest Supply (fictional)",
        "planted_issues": [
            "rigging and offloading excluded",
            "price valid for 15 days",
        ],
    },
    "submittal_compliance": [
        {"item_id": "SWBD-01", "match": "short-circuit", "status": "Deviates"},
        {"item_id": "SWBD-01", "match": "enclosure", "status": "Complies"},
    ],
    "delivery_risk": {"late_items": ["GEN-01", "ATS-02"]},
}


def finding(summary, status, item_id=None, quote="", verified=True):
    cites = [{"quote": quote, "verified": verified}] if quote else []
    return {
        "summary": summary,
        "status": status,
        "item_id": item_id,
        "citations": cites,
    }


def make_report():
    return {
        "run_id": "test",
        "total_latency_s": 12.5,
        "total_cost_usd": 0.01,
        "results": [
            {
                "specialist": "bid_leveling",
                "needs_human_review": False,
                "summary": {"recommended_vendor": "Pinecrest Supply (fictional)"},
                "findings": [
                    finding(
                        "Rigging and offloading excluded",
                        "Excluded",
                        quote="rigging excluded",
                    )
                ],
            },
            {
                "specialist": "submittal_compliance",
                "needs_human_review": True,
                "summary": {},
                "findings": [
                    finding(
                        "Short-circuit rating 50 kA vs 65 kA required",
                        "Deviates",
                        "SWBD-01",
                    ),
                    finding(
                        "Enclosure rating not stated",
                        "Missing",
                        "SWBD-01",
                        quote="x",
                        verified=False,
                    ),
                ],
            },
            {
                "specialist": "delivery_risk",
                "needs_human_review": False,
                "summary": {
                    "ranked_items": [
                        {"item_id": "GEN-01"},
                        {"item_id": "SWBD-02"},
                        {"item_id": "PNL-01"},
                    ]
                },
                "findings": [],
            },
        ],
    }


def test_scores():
    s = score(make_report(), GOLD)
    assert s["bid_vendor_correct"] is True
    assert s["bid_issues_found"] == "1/2"
    assert s["compliance_correct"] == "1/2"
    assert s["late_items_in_top3"] == "1/2"
    assert s["citations_verified"] == "1/2"
    assert s["flagged_for_review"] == "1/3"


def test_missing_sections_are_skipped():
    s = score(make_report(), {})
    assert "bid_vendor_correct" not in s
    assert "citations_verified" in s


def test_vendor_match_ignores_fictional_tag_and_case():
    report = make_report()
    report["results"][0]["summary"]["recommended_vendor"] = "PINECREST SUPPLY"
    assert score(report, GOLD)["bid_vendor_correct"] is True

    report["results"][0]["summary"]["recommended_vendor"] = "Pinecrest Supply Co (fictional)"
    assert score(report, GOLD)["bid_vendor_correct"] is False

    report["results"][0]["summary"]["recommended_vendor"] = None
    assert score(report, GOLD)["bid_vendor_correct"] is False
