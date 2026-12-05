import json
from pathlib import Path
from types import SimpleNamespace

from procure.specialists import submittal_compliance


def _write_minimal_pdf(path: Path, lines: list[str]) -> None:
    escaped = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in lines]
    text_ops = ["BT", "/F1 11 Tf", "50 760 Td"]
    for idx, line in enumerate(escaped):
        if idx > 0:
            text_ops.append("0 -16 Td")
        text_ops.append(f"({line}) Tj")
    text_ops.append("ET")
    stream = "\n".join(text_ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    header = b"%PDF-1.4\n"
    offsets = []
    body = bytearray()
    for obj in objs:
        offsets.append(len(header) + len(body))
        body.extend(obj)

    xref_pos = len(header) + len(body)
    xref = [f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1")]
    for off in offsets:
        xref.append(f"{off:010d} 00000 n \n".encode("latin-1"))

    trailer = f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    path.write_bytes(header + bytes(body) + b"".join(xref) + trailer)


def test_submittal_compliance_detects_deviation_and_verifies_quotes(tmp_path: Path, monkeypatch) -> None:
    spec_pdf = tmp_path / "spec.pdf"
    sub_pdf = tmp_path / "SWBD-01.pdf"
    _write_minimal_pdf(
        spec_pdf,
        [
            "PKG-ELEC-01 SPECIFICATION",
            "REQ-2.1.3 Short-Circuit Withstand Rating: minimum 65 kAIC at 480 VAC",
            "REQ-2.1.6 Safety Listing: UL 891 Listed dead-front switchboard",
        ],
    )
    _write_minimal_pdf(
        sub_pdf,
        [
            "Supplier: Northwind Electrical Supply (fictional)",
            "Short-Circuit Withstand Rating (SCCR): 42 kAIC at 480 VAC",
        ],
    )

    mock_payload = {
        "submittal_vendor": "Northwind Electrical Supply (fictional)",
        "checks": [
            {
                "req_id": "REQ-2.1.3",
                "parameter": "SCCR",
                "spec_requirement": "minimum 65 kAIC at 480 VAC",
                "submittal_value": "42 kAIC at 480 VAC",
                "status": "Complies",
                "summary": "SCCR rating checked.",
                "spec_page": 1,
                "spec_quote": "minimum 65 kAIC at 480 VAC",
                "submittal_page": 1,
                "submittal_quote": "42 kAIC at 480 VAC",
            },
            {
                "req_id": "REQ-2.1.6",
                "parameter": "Safety Listing",
                "spec_requirement": "UL 891 Listed dead-front switchboard",
                "submittal_value": "Not stated",
                "status": "Missing",
                "summary": "UL 891 listing is omitted from the submittal.",
                "spec_page": 1,
                "spec_quote": "UL 891 Listed dead-front switchboard",
                "submittal_page": None,
                "submittal_quote": "",
            },
        ],
    }

    class FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(mock_payload)))],
                usage=SimpleNamespace(prompt_tokens=120, completion_tokens=80),
            )

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setattr(submittal_compliance, "OpenAI", FakeOpenAI)

    res = submittal_compliance.run(
        package_id="PKG-ELEC-01",
        item_id="SWBD-01",
        spec_pdf=str(spec_pdf),
        submittal_pdf=str(sub_pdf),
        awarded_vendor="Northwind Electrical Supply (fictional)",
    )

    assert res.specialist == "submittal_compliance"
    assert res.summary["item_status"] == "Revise and resubmit"
    assert res.needs_human_review is True
    assert res.findings[0].status == "Deviates"
    assert all(c.verified for f in res.findings for c in f.citations)
