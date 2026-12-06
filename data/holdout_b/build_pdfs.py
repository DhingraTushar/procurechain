"""Builds the holdout (scenario B) documents: spec, three bids and one submittal.

Different package from scenario A (automatic transfer switches instead of switchboards),
different companies, different numbers. Answers are in eval/gold_b.json, which was
written before this file.

All companies are fictional and labelled as such on every page. No real model numbers.

Run:  python data/holdout_b/build_pdfs.py      (needs reportlab)
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

HERE = Path(__file__).parent
SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=SS["Heading1"], fontSize=14, spaceAfter=4)
H2 = ParagraphStyle("H2", parent=SS["Heading2"], fontSize=11, spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("B", parent=SS["BodyText"], fontSize=10, leading=13, spaceAfter=4)
SMALL = ParagraphStyle("S", parent=SS["BodyText"], fontSize=8, leading=10, spaceAfter=2)
CELL = ParagraphStyle("C", parent=SS["BodyText"], fontSize=9, leading=11)

PKG = "PKG-ELEC-02"
SECTION = "Section 26 36 23"
BID_DATE = "3 November 2026"
TO_LINE = f"To: Data Center Build - Phase 1 procurement team | Package {PKG} | {SECTION}"


def p(text, style=BODY):
    return Paragraph(text, style)


def money(n):
    return f"{n:,.0f}"


def table(rows, widths):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def price_table(rows):
    total = sum(r[2] for r in rows)
    data = [["Scope ID", "Description", "Amount (USD)"]]
    data += [[s, d, money(a)] for s, d, a in rows]
    data.append(["", "<b>TOTAL BID PRICE</b>", f"<b>{money(total)}</b>"])
    return table(data, [0.8, 4.6, 1.2])


def build(path, footer_label, pages):
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.9 * inch, 0.55 * inch, footer_label)
        canvas.drawRightString(7.6 * inch, 0.55 * inch, f"Page {doc.page}")
        canvas.restoreState()

    story = []
    for i, flow in enumerate(pages):
        story += flow
        if i < len(pages) - 1:
            story.append(PageBreak())
    path.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(path),
        pagesize=letter,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.9 * inch,
        title=footer_label,
        author="Sample data (fictional)",
    ).build(story, onFirstPage=footer, onLaterPages=footer)


# ---------------------------------------------------------------- spec


def spec():
    scope = [
        ["Scope ID", "Required Scope Item", "Requirement"],
        [
            "SCP-01",
            "Automatic Transfer Switch (ATS-01)",
            "1200 A, 4-pole, open-transition automatic transfer switch for the UPS input, per Section 2.",
        ],
        [
            "SCP-02",
            "Automatic Transfer Switch (ATS-02)",
            "600 A, 4-pole, open-transition automatic transfer switch for mechanical loads, per Section 2.",
        ],
        [
            "SCP-03",
            "Factory Testing",
            "Manufacturer's standard production tests plus witnessed transfer and timing tests before shipment.",
        ],
        [
            "SCP-04",
            "Freight, Rigging and Unloading",
            "FOB destination delivery, unloading and setting each switch in place in the generator yard "
            "electrical room.",
        ],
        [
            "SCP-05",
            "Field Start-Up and Commissioning",
            "Manufacturer field technician for controller programming, transfer testing under load and "
            "energization support.",
        ],
        [
            "SCP-06",
            "Extended Warranty",
            "Minimum three (3) years parts and on-site labor from date of energization.",
        ],
    ]
    reqs = [
        ["Req ID", "Parameter", "Requirement"],
        ["REQ-2.1.1", "System voltage", "480Y/277 VAC, 3-phase, 4-wire, 60 Hz"],
        ["REQ-2.1.2", "Continuous current, ATS-01", "1200 A"],
        ["REQ-2.1.3", "Continuous current, ATS-02", "600 A"],
        [
            "REQ-2.1.4",
            "Withstand and closing rating (WCR)",
            "Not less than 65 kA RMS symmetrical at 480 VAC",
        ],
        ["REQ-2.1.5", "Poles / neutral", "4-pole, switched neutral"],
        ["REQ-2.1.6", "Listing", "UL 1008 listed for emergency and standby systems"],
        ["REQ-2.1.7", "Enclosure", "NEMA Type 1, indoor"],
        [
            "REQ-3.1.1",
            "Controller communications",
            "Modbus TCP/IP port for the building management system",
        ],
        ["REQ-3.1.2", "Engine start time delay", "Adjustable, 0 to 10 seconds"],
        [
            "REQ-3.1.3",
            "Seismic qualification",
            "Certified to the project seismic criteria; certificate to state the S_DS value",
        ],
    ]
    page1 = [
        p(f"{SECTION} - Automatic Transfer Switches", H1),
        p(
            f"Package ID: {PKG} | Project: Data Center Build - Phase 1 | Revision: Rev 0 (Baseline)",
            SMALL,
        ),
        p(
            "Fictional sample specification. Adapted in structure from public UFGS Division 26 electrical "
            "specifications (WBDG); all company names and project identifiers are fictional.",
            SMALL,
        ),
        p("1. General and Commercial Requirements", H2),
        p(
            f"1.1 Package Summary: Furnish, test, deliver, set in place and commission two (2) automatic transfer "
            f"switches for the Phase 1 generator plant under Package {PKG}."
        ),
        table(scope, [0.8, 2.0, 3.8]),
        p(
            "1.2 Commercial Bidding Rules: Proposals shall hold firm pricing for a minimum of 60 calendar days "
            "from the bid date. Escalation tied to copper, steel or other commodity indices is not accepted."
        ),
        p("1.3 Delivery: Equipment shall be delivered to site within 16 weeks of purchase order release."),
        p(
            "1.4 Bid Form: Price every scope item SCP-01 to SCP-06 separately. Any exclusion or qualification "
            "must be listed by scope ID."
        ),
    ]
    page2 = [
        p("2. Equipment Requirements", H2),
        p("Each transfer switch shall meet the following. Submittals shall state a value for every item."),
        table(reqs, [0.9, 2.2, 3.5]),
        Spacer(1, 6),
        p("3. Submittals", H2),
        p(
            "Product data sheets for ATS-01 and ATS-02 are due within 2 weeks of award. Submittals that deviate "
            "from Section 2 will be returned for revision and resubmission."
        ),
    ]
    build(HERE / "spec.pdf", f"{SECTION} - {PKG} - FICTIONAL SAMPLE", [page1, page2])


# ---------------------------------------------------------------- bids


def bid_header(company, bid_no):
    return [
        p(company, H1),
        p(
            "Fictional company - sample data prepared for the Kaya AI Grand Challenge",
            SMALL,
        ),
        p(f"Bid No. {bid_no} | Date: {BID_DATE}", SMALL),
        p(TO_LINE, SMALL),
        Spacer(1, 6),
    ]


def bluestone():
    rows = [
        (
            "SCP-01",
            "Automatic transfer switch ATS-01, 1200 A, 4-pole, 480Y/277 V",
            74000,
        ),
        (
            "SCP-02",
            "Automatic transfer switch ATS-02, 600 A, 4-pole, 480Y/277 V",
            43000,
        ),
        (
            "SCP-03",
            "Factory production tests and witnessed transfer/timing tests",
            6000,
        ),
        ("SCP-04", "Freight FOB destination, unloading and setting in place", 8000),
        ("SCP-05", "Field start-up, controller programming and commissioning", 12000),
        ("SCP-06", "Extended warranty, 3 years parts and on-site labor", 7000),
    ]
    name = "Bluestone Electrical Products (fictional)"
    page1 = bid_header(name, "BEP-2207") + [
        p(f"{name} is pleased to quote the transfer switches required under {SECTION}."),
        price_table(rows),
        Spacer(1, 6),
        p("Quoted lead time: 14 weeks from purchase order release to delivery on site."),
        p("Price validity: 90 calendar days from the bid date."),
        p("Payment terms: 10% with order, 80% on delivery, 10% on energization."),
    ]
    page2 = [
        p("Clarifications", H2),
        p("1. Witness testing will be scheduled with the owner at least ten working days in advance."),
        p("2. Field technician visits are based on two site trips; additional trips at standard daily rates."),
        p("3. Submittal data sheets will be issued within ten working days of award."),
    ]
    build(
        HERE / "bids" / "bid_bluestone.pdf",
        "Bluestone Electrical Products - Bid BEP-2207 - FICTIONAL SAMPLE",
        [page1, page2],
    )


def kestrel():
    # lowest headline price, but start-up/commissioning is pushed to "others" on page 2
    rows = [
        ("SCP-01", "ATS-01, 1200 A, 4-pole open-transition transfer switch", 76000),
        ("SCP-02", "ATS-02, 600 A, 4-pole open-transition transfer switch", 44500),
        ("SCP-03", "Factory testing incl. witnessed transfer tests", 5500),
        ("SCP-04", "Delivery to site, unloading and placement", 8500),
        ("SCP-06", "Three-year extended warranty, parts and labor", 7000),
    ]
    name = "Kestrel Power Controls (fictional)"
    page1 = bid_header(name, "KPC-11-094") + [
        p(f"Kestrel Power Controls offers the equipment and services below, covering the requirements of {SECTION}."),
        price_table(rows),
        Spacer(1, 6),
        p("Quoted lead time: 15 weeks after receipt of approved drawings."),
        p("Price validity: 60 days."),
    ]
    page2 = [
        p("Notes and Qualifications", H2),
        p("1. Prices are in USD and exclude local taxes."),
        p(
            "2. Start-up and commissioning are by others and are not part of this offer. A Kestrel technician can "
            "be provided under a separate service order."
        ),
        p("3. Drawings for approval will be issued two weeks after order."),
    ]
    build(
        HERE / "bids" / "bid_kestrel.pdf",
        "Kestrel Power Controls - Bid KPC-11-094 - FICTIONAL SAMPLE",
        [page1, page2],
    )


def redfern():
    # no warranty line at all, short price validity, and a lead time past the 16-week limit
    rows = [
        ("SCP-01", "Transfer switch ATS-01, 1200 A, 4P, 480Y/277 VAC", 77000),
        ("SCP-02", "Transfer switch ATS-02, 600 A, 4P, 480Y/277 VAC", 45000),
        ("SCP-03", "Factory tests with owner witness", 6500),
        ("SCP-04", "Freight, unloading and rigging into position", 9000),
        ("SCP-05", "Start-up and commissioning by factory technician", 12500),
    ]
    name = "Redfern Controls Ltd. (fictional)"
    page1 = bid_header(name, "RCL/Q/5531") + [
        p(f"Redfern Controls Ltd. submits the following proposal for {SECTION}."),
        price_table(rows),
        Spacer(1, 6),
        p("Lead time: 20 weeks from order to delivery."),
        p("Standard manufacturer's warranty applies."),
    ]
    page2 = [
        p("Commercial Terms", H2),
        p("Prices are firm for thirty (30) calendar days from the date of this proposal."),
        p("Payment: 30% advance, balance before dispatch."),
        p("Delivery dates are subject to confirmation at the time of order."),
    ]
    build(
        HERE / "bids" / "bid_redfern.pdf",
        "Redfern Controls Ltd. - Bid RCL/Q/5531 - FICTIONAL SAMPLE",
        [page1, page2],
    )


# ---------------------------------------------------------------- submittal


def submittal_ats01():
    lines = [
        "PRODUCT SUBMITTAL DATA SHEET - ITEM ATS-01",
        f"Package ID: {PKG} | Item ID: ATS-01 | Revision: Rev 0",
        "Supplier: Bluestone Electrical Products (fictional)",
        "Equipment: 1200 A Automatic Transfer Switch (Generic Series AT-1200)",
    ]
    ratings = [
        "System Voltage: 480Y/277 VAC, 3-Phase, 4-Wire, 60 Hz",
        "Continuous Current Rating: 1200 A",
        "Withstand and Closing Rating (WCR): 50 kA RMS symmetrical at 480 VAC",
        "Poles: 4-pole with switched neutral",
        "Enclosure: NEMA Type 1 indoor, floor-standing",
    ]
    controls = [
        "Controller: microprocessor based, Modbus TCP/IP port included",
        "Engine start time delay: adjustable 0 to 10 seconds",
        "Seismic: certified to IBC 2021, S_DS = 1.5 g",
        "Testing: standard production tests per manufacturer procedure",
    ]
    page = (
        [p(lines[0], H1)]
        + [p(t, SMALL) for t in lines[1:]]
        + [
            p("1. ELECTRICAL RATINGS & CONSTRUCTION", H2),
            *[p(f"- {t}") for t in ratings],
            p("2. CONTROLS, QUALIFICATION & TESTING", H2),
            *[p(f"- {t}") for t in controls],
        ]
    )
    build(
        HERE / "submittals" / "ATS-01.pdf",
        "Bluestone Electrical Products - ATS-01 submittal - FICTIONAL SAMPLE",
        [page],
    )


if __name__ == "__main__":
    spec()
    bluestone()
    kestrel()
    redfern()
    submittal_ats01()
    print("written to", HERE)
