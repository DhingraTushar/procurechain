from procure.common.schemas import Citation, Finding

REVIEW_THRESHOLD = 0.70


def finding_confidence(model_conf: float, citations: list[Citation]) -> float:
    # the model's own rating isn't worth much alone -- scale it by how many
    # of its citations we could actually find in the source
    if not citations:
        return 0.0
    share = sum(c.verified for c in citations) / len(citations)
    return round(min(max(model_conf, 0.0), 1.0) * share, 2)


def run_confidence(findings: list[Finding]) -> float:
    # weakest finding sets the bar for the whole run
    return round(min((f.confidence for f in findings), default=0.0), 2)


def needs_review(conf: float, reasons: list[str] | None = None) -> tuple[bool, list[str]]:
    reasons = list(reasons or [])
    if conf < REVIEW_THRESHOLD:
        reasons.insert(0, f"confidence {conf:.2f} below {REVIEW_THRESHOLD}")
    return bool(reasons), reasons
