"""Delivery risk -- P4's.

Stub. bid_result and submittal_results are the other two specialists'
outputs as dicts (whatever .model_dump() gives). summary needs:
    ranked_items  (list of dicts, each with item_id)
    assumptions   (every buffer/threshold you used, so it's not a black box)
"""

from procure.common.schemas import RunMeta, SpecialistResult

IS_STUB = True


def run(
    package_id: str,
    schedule_csv: str,
    po_csv: str,
    bid_result: dict | None = None,
    submittal_results: list[dict] | None = None,
) -> SpecialistResult:
    return SpecialistResult(
        specialist="delivery_risk",
        package_id=package_id,
        summary={"ranked_items": [], "assumptions": {}},
        confidence=0.0,
        needs_human_review=True,
        review_reasons=["stub"],
        meta=RunMeta(model="stub"),
    )
