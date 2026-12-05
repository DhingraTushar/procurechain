"""Shared extraction helper for P2/P3: pdf -> cited, verified Findings.

findings, pages, meta = extract_findings(
    "data/scenario_a/bids/northwind.pdf",
    task="List every exclusion, including ones buried in notes or footnotes.",
    kind="exclusion",
    id_prefix="EXCL",
)
"""

from pathlib import Path

from pydantic import BaseModel, Field

from procure.common.citations import verify_pdf
from procure.common.confidence import finding_confidence
from procure.common.docs import load_pdf, pdf_for_prompt
from procure.common.llm import ask_json
from procure.common.schemas import Citation, Finding

SYSTEM = """You are a careful construction procurement analyst.
Use only the document text you are given. Pages are marked [[PAGE n]].
For every item, give the page number and a quote copied exactly from that page (25 words max).
If nothing matches the task, return an empty list. Never invent vendors, prices, model numbers or terms.
If you're unsure about an item, give it a low confidence instead of leaving it out."""


class Item(BaseModel):
    summary: str
    status: str
    item_id: str | None = None
    page: int
    quote: str
    confidence: float = Field(ge=0, le=1)


class ItemList(BaseModel):
    items: list[Item]


def extract_findings(pdf_path: str, task: str, kind: str, id_prefix: str, hint: str = ""):
    """Returns (findings, pages, meta). Items with a quote we can't find come back as Unclear."""
    pages = load_pdf(pdf_path)
    prompt = f"TASK: {task}\n"
    if hint:
        prompt += f"{hint}\n"
    prompt += f"\nDOCUMENT ({Path(pdf_path).name}):\n{pdf_for_prompt(pages)}"

    result, meta = ask_json(SYSTEM, prompt, ItemList)
    return to_findings(result.items, pdf_path, pages, kind, id_prefix), pages, meta


def to_findings(items: list[Item], pdf_path: str, pages: dict[int, str], kind: str, id_prefix: str) -> list[Finding]:
    out = []
    for n, item in enumerate(items, start=1):
        cite = verify_pdf(Citation(source_file=pdf_path, page=item.page, quote=item.quote), pages)
        status, summary = item.status, item.summary
        if not cite.verified:
            status = "Unclear"
            summary = f"[quote not found in source] {summary}"
        out.append(
            Finding(
                id=f"{id_prefix}-{n:02d}",
                item_id=item.item_id,
                kind=kind,
                status=status,
                summary=summary,
                citations=[cite],
                confidence=finding_confidence(item.confidence, [cite]),
            )
        )
    return out
