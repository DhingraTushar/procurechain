import pytest
from pydantic import ValidationError

from procure.common.schemas import Finding, SpecialistResult
from procure.specialists import bid_leveling, delivery_risk, submittal_compliance


def test_confidence_out_of_range():
    with pytest.raises(ValidationError):
        Finding(id="X", kind="k", status="s", summary="s", confidence=1.5)


def test_typo_in_specialist_name():
    with pytest.raises(ValidationError):
        SpecialistResult(
            specialist="bid_levelling",
            package_id="P",
            confidence=0,
            needs_human_review=True,
            meta={"model": "t"},
        )


# catches anyone accidentally dropping a handoff key when replacing a stub
def test_handoff_keys_present():
    bid = bid_leveling.run("PKG", "spec.pdf", ["a.pdf", "b.pdf"])
    sub = submittal_compliance.run("PKG", "SWBD-01", "spec.pdf", "SWBD-01.pdf")
    risk = delivery_risk.run("PKG", "schedule.csv", "po.csv", bid.model_dump(), [sub.model_dump()])

    assert {"recommended_vendor", "award_items"} <= bid.summary.keys()
    assert {"item_id", "item_status"} <= sub.summary.keys()
    assert {"ranked_items", "assumptions"} <= risk.summary.keys()
