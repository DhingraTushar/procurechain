from typing import Literal

from pydantic import BaseModel, Field

# bump this whenever a field is renamed or removed
SCHEMA_VERSION = "1.0"

SpecialistName = Literal["bid_leveling", "submittal_compliance", "delivery_risk"]


class Citation(BaseModel):
    source_file: str
    page: int | None = None  # PDFs only, 1-indexed
    row: int | None = None  # CSV/XLSX only, Excel numbering (header is row 1)
    quote: str
    # only citations.py sets this, after finding the quote in the source.
    # never copy it from model output.
    verified: bool = False


class Finding(BaseModel):
    id: str
    item_id: str | None = None  # this is what links records across specialists
    kind: str
    status: str
    summary: str
    citations: list[Citation] = []
    confidence: float = Field(ge=0, le=1)


class RunMeta(BaseModel):
    model: str
    latency_s: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    est_cost_usd: float = 0.0


class SpecialistResult(BaseModel):
    """What every specialist's run() returns."""

    schema_version: str = SCHEMA_VERSION
    specialist: SpecialistName
    package_id: str
    findings: list[Finding] = []
    # free-form per specialist, but the handoff keys listed in each
    # specialist's docstring have to be in here
    summary: dict = {}
    confidence: float = Field(ge=0, le=1)
    needs_human_review: bool
    review_reasons: list[str] = []
    meta: RunMeta


class AwardItem(BaseModel):
    """One entry in bid_leveling's summary["award_items"]."""

    item_id: str
    vendor: str
    quoted_lead_time_weeks: float | None = None
    citation: Citation | None = None


# the only values compliance may put in summary["item_status"]
ItemStatus = Literal["Approve", "Revise and resubmit", "Review"]
