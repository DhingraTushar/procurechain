import asyncio
import json

import pytest
from fastmcp import Client

from procure import pipeline, server
from procure.common.handoff import HandoffError, award_items, item_status
from procure.common.schemas import RunMeta, SpecialistResult


def result(name, summary, package_id="PKG"):
    return SpecialistResult(
        specialist=name,
        package_id=package_id,
        summary=summary,
        confidence=0.9,
        needs_human_review=False,
        meta=RunMeta(model="fake"),
    )


def fake(name, summary):
    return lambda package_id, *args: result(name, summary, package_id)


@pytest.fixture
def scenario(tmp_path):
    sc = tmp_path / "sc"
    (sc / "bids").mkdir(parents=True)
    (sc / "submittals").mkdir()
    (sc / "scenario.json").write_text(json.dumps({"package_id": "PKG-T"}))
    for f in ["spec.pdf", "bids/a.pdf", "bids/b.pdf", "submittals/GEN-01.pdf"]:
        (sc / f).write_bytes(b"")
    return sc


def test_handoff_readers():
    bid = result(
        "bid_leveling",
        {
            "award_items": [
                {"item_id": "GEN-01", "vendor": "V", "quoted_lead_time_weeks": 30}
            ]
        },
    )
    assert award_items(bid.model_dump())[0].quoted_lead_time_weeks == 30

    sub = result(
        "submittal_compliance",
        {"item_id": "GEN-01", "item_status": "Revise and resubmit"},
    )
    assert item_status([sub.model_dump()]) == {"GEN-01": "Revise and resubmit"}

    with pytest.raises(HandoffError):
        item_status(
            [
                result(
                    "submittal_compliance",
                    {"item_id": "GEN-01", "item_status": "maybe"},
                ).model_dump()
            ]
        )
    with pytest.raises(HandoffError):
        award_items(result("bid_leveling", {}).model_dump())


def test_pipeline_passes_results_along(scenario, tmp_path, monkeypatch):
    seen = {}

    def fake_risk(package_id, schedule, po, bid, subs):
        seen["vendor"] = bid["summary"]["recommended_vendor"]
        seen["status"] = subs[0]["summary"]["item_status"]
        return result("delivery_risk", {"ranked_items": []}, package_id)

    bid_summary = {"recommended_vendor": "V", "award_items": []}
    sub_summary = {"item_id": "GEN-01", "item_status": "Approve"}
    monkeypatch.setattr(pipeline.bid_leveling, "run", fake("bid_leveling", bid_summary))
    monkeypatch.setattr(
        pipeline.submittal_compliance, "run", fake("submittal_compliance", sub_summary)
    )
    monkeypatch.setattr(pipeline.delivery_risk, "run", fake_risk)

    rep = pipeline.run(str(scenario), out_dir=str(tmp_path / "out"))

    assert [r["specialist"] for r in rep["results"]] == [
        "bid_leveling",
        "submittal_compliance",
        "delivery_risk",
    ]
    assert seen == {"vendor": "V", "status": "Approve"}
    assert (tmp_path / "out" / "report.md").exists()


def test_server_tools(monkeypatch):
    stub = fake("bid_leveling", {"recommended_vendor": None, "award_items": []})
    monkeypatch.setattr(server.bid_leveling, "run", stub)

    async def go():
        async with Client(server.mcp) as client:
            tools = {t.name for t in await client.list_tools()}
            res = await client.call_tool(
                "level_bids",
                {"package_id": "P", "spec_pdf": "s.pdf", "bid_pdfs": ["a.pdf"]},
            )
            return tools, res.data

    tools, data = asyncio.run(go())
    assert tools == {
        "level_bids",
        "check_submittal",
        "assess_delivery_risk",
        "run_package_review",
    }
    assert data["specialist"] == "bid_leveling"
