"""Submittal compliance specialist (P3)."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import pdfplumber
from dotenv import load_dotenv
from openai import OpenAI

from procure.common.schemas import Citation, Finding, ItemStatus, RunMeta, SpecialistResult

IS_STUB = False

SYSTEM_PROMPT = """You are a senior electrical and construction submittal compliance engineer.
Compare every technical requirement in the project specification against the supplier submittal data sheet
for the target item_id.

Return ONLY valid JSON with this exact schema:
{
  "submittal_vendor": "Vendor name from submittal or null",
  "checks": [
    {
      "req_id": "Spec requirement ID (e.g. REQ-2.1.3) or REQ-01",
      "parameter": "Short parameter name",
      "spec_requirement": "Exact requirement from spec",
      "submittal_value": "Submitted value/text or 'Not stated'",
      "status": "Complies | Deviates | Missing | Unclear",
      "summary": "One concise sentence comparing submittal vs spec",
      "spec_page": 1,
      "spec_quote": "Verbatim exact substring copied from spec PDF",
      "submittal_page": 1,
      "submittal_quote": "Verbatim exact substring copied from submittal PDF, or empty string if Missing"
    }
  ]
}

Strict classification rules:
- "Complies": Submittal explicitly meets or exceeds the spec requirement.
- "Deviates": Submittal states a value below a spec minimum, contradicts a requirement, or explicitly excludes
  a required feature.
- "Missing": Spec requires a standard, listing, test, or parameter that is completely omitted from the submittal.
  Leave submittal_quote as "".
- "Unclear": Submittal mentions the topic ambiguously without giving the required quantitative rating or
  certification needed to confirm compliance.
- Every spec_quote and submittal_quote MUST be an exact character-for-character substring from the provided
  PDF text so it can be programmatically verified."""


def _extract_pdf_pages(pdf_path: Path) -> list[tuple[int, str]]:
    pages: list[tuple[int, str]] = []
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            pages.append((idx, text))
    return pages


def _normalize_ws(text: str) -> str:
    return " ".join(text.split()).lower()


def _verify_quote(pages: list[tuple[int, str]], page_num: int | None, quote: str) -> tuple[int | None, bool]:
    norm_quote = _normalize_ws(quote)
    if len(norm_quote) < 4:
        return page_num, False

    page_map = {p: _normalize_ws(t) for p, t in pages}
    if page_num in page_map and norm_quote in page_map[page_num]:
        return page_num, True

    for p, norm_text in page_map.items():
        if norm_quote in norm_text:
            return p, True

    return page_num, False


def _enforce_numeric_minimums(status: str, spec_req: str, sub_val: str) -> str:
    min_match = re.search(
        r"(?:>=|≥|minimum|min\.?|at least)\s*(\d+(?:\.\d+)?)\s*(kaic|ka|amps|a|vac|v|hz|%)\b",
        spec_req,
        flags=re.IGNORECASE,
    )
    if not min_match:
        return status

    req_val = float(min_match.group(1))
    unit = re.escape(min_match.group(2))
    sub_match = re.search(rf"(\d+(?:\.\d+)?)\s*{unit}\b", sub_val, flags=re.IGNORECASE)
    if sub_match and float(sub_match.group(1)) < req_val:
        return "Deviates"
    return status


def _format_pages_for_prompt(label: str, pages: list[tuple[int, str]]) -> str:
    chunks = [f"=== {label} ==="]
    for page_num, text in pages:
        chunks.append(f"[Page {page_num}]\n{text}")
    return "\n".join(chunks)


def _estimate_cost(in_tokens: int, out_tokens: int) -> float:
    price_in = float(os.getenv("PRICE_IN_PER_MTOK", "1.50"))
    price_out = float(os.getenv("PRICE_OUT_PER_MTOK", "7.50"))
    return round((in_tokens * price_in + out_tokens * price_out) / 1_000_000, 6)


def _review_fallback(
    package_id: str,
    item_id: str,
    awarded_vendor: str | None,
    reason: str,
    t0: float,
    model: str = "none",
) -> SpecialistResult:
    return SpecialistResult(
        specialist="submittal_compliance",
        package_id=package_id,
        findings=[],
        summary={
            "item_id": item_id,
            "item_status": "Review",
            "awarded_vendor": awarded_vendor,
            "counts": {"complies": 0, "deviates": 0, "missing": 0, "unclear": 0},
        },
        confidence=0.0,
        needs_human_review=True,
        review_reasons=[reason],
        meta=RunMeta(model=model, latency_s=round(time.perf_counter() - t0, 3)),
    )


def run(
    package_id: str,
    item_id: str,
    spec_pdf: str,
    submittal_pdf: str,
    awarded_vendor: str | None = None,
) -> SpecialistResult:
    t0 = time.perf_counter()
    load_dotenv()

    spec_path = Path(spec_pdf)
    sub_path = Path(submittal_pdf)
    if not spec_path.is_file() or not sub_path.is_file():
        missing_files = [p for p in (spec_pdf, submittal_pdf) if not Path(p).is_file()]
        return _review_fallback(
            package_id=package_id,
            item_id=item_id,
            awarded_vendor=awarded_vendor,
            reason=f"Input PDF not found: {', '.join(missing_files)}",
            t0=t0,
        )

    api_key = os.getenv("LLM_API_KEY")
    model_name = os.getenv("LLM_MODEL", "gemini-4-hydrogen")
    base_url = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")

    if not api_key:
        return _review_fallback(
            package_id=package_id,
            item_id=item_id,
            awarded_vendor=awarded_vendor,
            reason="LLM_API_KEY is not configured",
            t0=t0,
            model=model_name,
        )

    try:
        spec_pages = _extract_pdf_pages(spec_path)
        sub_pages = _extract_pdf_pages(sub_path)
    except Exception as exc:
        return _review_fallback(
            package_id=package_id,
            item_id=item_id,
            awarded_vendor=awarded_vendor,
            reason=f"Failed to read PDF text: {exc}",
            t0=t0,
            model=model_name,
        )

    user_prompt = (
        f"Package ID: {package_id}\n"
        f"Target Item ID: {item_id}\n"
        f"Expected Awarded Vendor: {awarded_vendor or 'Not specified'}\n\n"
        f"{_format_pages_for_prompt(f'SPECIFICATION ({spec_path.name})', spec_pages)}\n\n"
        f"{_format_pages_for_prompt(f'SUBMITTAL ({sub_path.name})', sub_pages)}"
    )

    try:
        client = OpenAI(api_key=api_key, base_url=base_url)
        response = client.chat.completions.create(
            model=model_name,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        raw_content = response.choices[0].message.content or "{}"
        parsed: dict[str, Any] = json.loads(raw_content)
    except Exception as exc:
        return _review_fallback(
            package_id=package_id,
            item_id=item_id,
            awarded_vendor=awarded_vendor,
            reason=f"LLM compliance evaluation failed: {exc}",
            t0=t0,
            model=model_name,
        )

    usage = getattr(response, "usage", None)
    in_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
    out_tokens = int(getattr(usage, "completion_tokens", 0) or 0)

    findings: list[Finding] = []
    review_reasons: list[str] = []

    submittal_vendor = parsed.get("submittal_vendor")
    if awarded_vendor and isinstance(submittal_vendor, str) and submittal_vendor.strip():
        norm_awarded = _normalize_ws(awarded_vendor.replace("(fictional)", ""))
        norm_sub = _normalize_ws(submittal_vendor.replace("(fictional)", ""))
        if norm_awarded and norm_sub and norm_awarded not in norm_sub and norm_sub not in norm_awarded:
            v_page, v_verified = _verify_quote(sub_pages, 1, submittal_vendor)
            findings.append(
                Finding(
                    id="SUB-00",
                    item_id=item_id,
                    kind="vendor_mismatch",
                    status="Deviates",
                    summary=(
                        f"Submittal vendor '{submittal_vendor}' does not match awarded vendor '{awarded_vendor}'."
                    ),
                    citations=[
                        Citation(
                            source_file=sub_path.name,
                            page=v_page,
                            quote=submittal_vendor,
                            verified=v_verified,
                        )
                    ],
                    confidence=0.95 if v_verified else 0.7,
                )
            )

    valid_statuses = {"Complies", "Deviates", "Missing", "Unclear"}
    for idx, check in enumerate(parsed.get("checks", []), start=1):
        req_id = str(check.get("req_id") or f"REQ-{idx:02d}")
        spec_req = str(check.get("spec_requirement") or "")
        sub_val = str(check.get("submittal_value") or "")
        raw_status = str(check.get("status") or "Unclear").strip()
        status = raw_status if raw_status in valid_statuses else "Unclear"
        status = _enforce_numeric_minimums(status, spec_req, sub_val)

        citations: list[Citation] = []
        spec_quote = str(check.get("spec_quote") or "").strip()
        if spec_quote:
            sp_page, sp_verified = _verify_quote(spec_pages, check.get("spec_page"), spec_quote)
            citations.append(
                Citation(
                    source_file=spec_path.name,
                    page=sp_page,
                    quote=spec_quote,
                    verified=sp_verified,
                )
            )

        sub_quote = str(check.get("submittal_quote") or "").strip()
        if sub_quote and status != "Missing":
            sb_page, sb_verified = _verify_quote(sub_pages, check.get("submittal_page"), sub_quote)
            citations.append(
                Citation(
                    source_file=sub_path.name,
                    page=sb_page,
                    quote=sub_quote,
                    verified=sb_verified,
                )
            )

        verified_count = sum(1 for c in citations if c.verified)
        if citations:
            finding_conf = round(0.65 + 0.30 * (verified_count / len(citations)), 2)
        else:
            finding_conf = 0.55

        findings.append(
            Finding(
                id=f"SUB-{idx:02d}",
                item_id=item_id,
                kind=f"requirement:{req_id}",
                status=status,
                summary=str(check.get("summary") or f"{req_id}: {status}"),
                citations=citations,
                confidence=finding_conf,
            )
        )

    counts = {
        "complies": sum(1 for f in findings if f.status == "Complies"),
        "deviates": sum(1 for f in findings if f.status == "Deviates"),
        "missing": sum(1 for f in findings if f.status == "Missing"),
        "unclear": sum(1 for f in findings if f.status == "Unclear"),
    }

    item_status: ItemStatus
    if counts["deviates"] > 0 or counts["missing"] > 0:
        item_status = "Revise and resubmit"
    elif counts["unclear"] > 0 or not findings:
        item_status = "Review"
    else:
        item_status = "Approve"

    if counts["deviates"] > 0:
        review_reasons.append(f"{counts['deviates']} specification deviation(s) detected")
    if counts["missing"] > 0:
        review_reasons.append(f"{counts['missing']} required specification item(s) missing from submittal")
    if counts["unclear"] > 0:
        review_reasons.append(f"{counts['unclear']} submittal item(s) unclear and require engineering review")
    if not findings:
        review_reasons.append("No specification requirements could be extracted for comparison")

    all_citations = [c for f in findings for c in f.citations]
    unverified = sum(1 for c in all_citations if not c.verified)
    if unverified > 0:
        review_reasons.append(f"{unverified} citation quote(s) could not be verified verbatim")

    if findings:
        avg_conf = sum(f.confidence for f in findings) / len(findings)
        overall_conf = round(max(0.0, min(1.0, avg_conf - 0.05 * counts["unclear"])), 2)
    else:
        overall_conf = 0.0

    needs_human_review = bool(review_reasons) or overall_conf < 0.75

    return SpecialistResult(
        specialist="submittal_compliance",
        package_id=package_id,
        findings=findings,
        summary={
            "item_id": item_id,
            "item_status": item_status,
            "awarded_vendor": awarded_vendor,
            "submittal_vendor": submittal_vendor,
            "counts": counts,
        },
        confidence=overall_conf,
        needs_human_review=needs_human_review,
        review_reasons=review_reasons,
        meta=RunMeta(
            model=model_name,
            latency_s=round(time.perf_counter() - t0, 3),
            input_tokens=in_tokens,
            output_tokens=out_tokens,
            est_cost_usd=_estimate_cost(in_tokens, out_tokens),
        ),
    )
