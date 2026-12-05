"""Bid leveling -- Tirth's.

Stub for now so the pipeline and server have something to call.
Keep the run() signature as is. summary needs:
    recommended_vendor  (str or None)
    award_items         (list of AwardItem dicts, see schemas.py)
Flip IS_STUB once the real thing works.
"""

from procure.common.schemas import RunMeta, SpecialistResult

IS_STUB = True


def run(package_id: str, spec_pdf: str, bid_pdfs: list[str]) -> SpecialistResult:
    return SpecialistResult(
        specialist="bid_leveling",
        package_id=package_id,
        summary={"recommended_vendor": None, "award_items": []},
        confidence=0.0,
        needs_human_review=True,
        review_reasons=["stub"],
        meta=RunMeta(model="stub"),
    )
