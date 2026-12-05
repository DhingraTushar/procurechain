"""Submittal compliance -- Arjun's.

Stub. Signature stays the same. summary needs:
    item_id
    item_status  ("Approve", "Revise and resubmit" or "Review")
Delivery risk reads item_status, so don't invent new values.
"""

from procure.common.schemas import RunMeta, SpecialistResult

IS_STUB = True


def run(
    package_id: str,
    item_id: str,
    spec_pdf: str,
    submittal_pdf: str,
    awarded_vendor: str | None = None,
) -> SpecialistResult:
    return SpecialistResult(
        specialist="submittal_compliance",
        package_id=package_id,
        # "Review" until we actually check anything
        summary={"item_id": item_id, "item_status": "Review"},
        confidence=0.0,
        needs_human_review=True,
        review_reasons=["stub"],
        meta=RunMeta(model="stub"),
    )
