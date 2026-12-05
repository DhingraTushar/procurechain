"""Check that quotes the model cites actually exist in the source.

Anything that fails here gets downgraded, never shown as fact.
"""

import pandas as pd
from rapidfuzz import fuzz

from procure.common.schemas import Citation

# pdf text extraction mangles spacing/line breaks, so exact match is too strict
FUZZY_MIN = 90


def _norm(text) -> str:
    return " ".join(str(text).lower().split())


def verify_pdf(c: Citation, pages: dict[int, str]) -> Citation:
    quote = _norm(c.quote)
    page = _norm(pages.get(c.page or -1, ""))
    ok = bool(quote) and (quote in page or fuzz.partial_ratio(quote, page) >= FUZZY_MIN)
    return c.model_copy(update={"verified": ok})


def verify_row(c: Citation, df: pd.DataFrame) -> Citation:
    match = df[df["_row"] == c.row]
    if match.empty or not c.quote.strip():
        return c.model_copy(update={"verified": False})
    row_text = _norm(" ".join(map(str, match.iloc[0].values)))
    return c.model_copy(update={"verified": _norm(c.quote) in row_text})
