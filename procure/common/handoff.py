"""Read what one specialist hands to the next, failing loudly if a contract key is missing.

Delivery risk should go through these instead of poking at raw dicts.
"""

from typing import get_args

from procure.common.schemas import AwardItem, ItemStatus, SpecialistResult


class HandoffError(ValueError):
    pass


def _load(result) -> SpecialistResult:
    if isinstance(result, SpecialistResult):
        return result
    return SpecialistResult.model_validate(result)


def award_items(bid_result) -> list[AwardItem]:
    if bid_result is None:
        return []
    res = _load(bid_result)
    if res.specialist != "bid_leveling":
        raise HandoffError(f"expected a bid_leveling result, got {res.specialist}")
    if "award_items" not in res.summary:
        raise HandoffError("bid_leveling summary has no award_items")
    return [AwardItem.model_validate(a) for a in res.summary["award_items"]]


def recommended_vendor(bid_result) -> str | None:
    if bid_result is None:
        return None
    return _load(bid_result).summary.get("recommended_vendor")


def item_status(submittal_results) -> dict[str, str]:
    allowed = set(get_args(ItemStatus))
    statuses = {}
    for r in submittal_results or []:
        res = _load(r)
        if res.specialist != "submittal_compliance":
            raise HandoffError(f"expected submittal_compliance, got {res.specialist}")
        item, status = res.summary.get("item_id"), res.summary.get("item_status")
        if not item or status not in allowed:
            raise HandoffError(f"bad item_id/item_status: {item!r}, {status!r}")
        statuses[item] = status
    return statuses
