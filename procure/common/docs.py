from pathlib import Path

import pandas as pd
import pdfplumber


def load_pdf(path: str) -> dict[int, str]:
    with pdfplumber.open(path) as pdf:
        # 1-indexed to match what you see in a pdf viewer
        return {i + 1: (p.extract_text() or "") for i, p in enumerate(pdf.pages)}


def pdf_for_prompt(pages: dict[int, str]) -> str:
    return "\n".join(f"[[PAGE {n}]]\n{text}" for n, text in pages.items())


def load_table(path: str) -> pd.DataFrame:
    p = Path(path)
    df = pd.read_csv(p) if p.suffix.lower() == ".csv" else pd.read_excel(p)
    df["_row"] = range(2, len(df) + 2)  # same row numbers as excel (header = 1)
    return df


def table_for_prompt(df: pd.DataFrame, source_file: str) -> str:
    name = Path(source_file).name
    cols = [c for c in df.columns if c != "_row"]
    lines = []
    for _, row in df.iterrows():
        cells = "; ".join(f"{c}={row[c]}" for c in cols)
        lines.append(f"{name} row {row['_row']}: {cells}")
    return "\n".join(lines)
