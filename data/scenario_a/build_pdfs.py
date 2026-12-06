"""Builds the Scenario A (dev) documents: the spec and the three bids for Bid Leveling.

spec.pdf reproduces the team's shared specification (scope SCP-01 to SCP-06, requirements
REQ-2.1.x and REQ-3.1.x, 60-day pricing, 18-week delivery) without the internal team notes,
so the document reads like a real spec and gives the agents no hints.
The bids answer that spec: scope items SCP-01 to SCP-06, items SWBD-01 and SWBD-02.

Everything here is FICTIONAL sample data. Company names are invented and marked
as fictional on every page. No real product model numbers are used.

Run:  python data/scenario_a/build_pdfs.py      (needs: pip install reportlab)
Writes: spec.pdf, bids/bid_northwind.pdf, bids/bid_pinecrest.pdf, bids/bid_alderwood.pdf
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).parent / "bids"
SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=SS["Heading1"], fontSize=14, spaceAfter=4)
H2 = ParagraphStyle("H2", parent=SS["Heading2"], fontSize=11, spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("B", parent=SS["BodyText"], fontSize=10, leading=13, spaceAfter=4)
SMALL = ParagraphStyle("S", parent=SS["BodyText"], fontSize=8, leading=10, spaceAfter=2)
CELL = ParagraphStyle("C", parent=SS["BodyText"], fontSize=9, leading=11)

BID_DATE = "12 October 2026"
TO_LINE = "To: Data Center Build - Phase 1 procurement team | Package PKG-ELEC-01 | Section 26 24 13"


def p(text, style=BODY):
    return Paragraph(text, style)


def money(n):
    return f"{n:,.0f}"


def make_doc(filename, footer_label, pages, out_dir=OUT):
    """pages: list of lists of flowables; one inner list per physical page."""

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(0.9 * inch, 0.55 * inch, footer_label)
        canvas.drawRightString(7.6 * inch, 0.55 * inch, f"Page {doc.page}")
        canvas.restoreState()

    story = []
    for i, flow in enumerate(pages):
        story.extend(flow)
        if i < len(pages) - 1:
            story.append(PageBreak())
    out_dir.mkdir(exist_ok=True)
    SimpleDocTemplate(
        str(out_dir / filename),
        pagesize=letter,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.9 * inch,
        title=footer_label,
        author="Sample data (fictional)",
    ).build(story, onFirstPage=footer, onLaterPages=footer)


def price_table(rows):
    """rows: (scope_id, description, amount). Returns the table and the total."""
    total = sum(r[2] for r in rows)
    data = [["Scope ID", "Description", "Amount (USD)"]]
    data += [[s, d, money(a)] for s, d, a in rows]
    data.append(["", "<b>TOTAL BID PRICE</b>", f"<b>{money(total)}</b>"])
    data = [[Paragraph(c, CELL) for c in r] for r in data]
    t = Table(data, colWidths=[0.8 * inch, 4.6 * inch, 1.2 * inch], repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
            ]
        )
    )
    return t, total


def letterhead(name, bid_no):
    return [
        p(f"{name} (fictional)", H1),
        p("Fictional company - sample data prepared for the Kaya AI Grand Challenge", SMALL),
        p(f"Bid No. {bid_no} | Date: {BID_DATE}", SMALL),
        p(TO_LINE, SMALL),
    ]


SWBD1 = "Main switchboard SWBD-01, 2000 A, 480Y/277 V, 65 kAIC"
SWBD2 = "Distribution switchboard SWBD-02, 800 A, 480Y/277 V, 65 kAIC"
TEST = "Factory witness testing, routine production tests and trip-unit injection testing"
FREIGHT = "Freight, rigging and unloading onto housekeeping pads, FOB destination"
STARTUP = "Field start-up and commissioning by manufacturer field engineer"
WARRANTY = "Extended warranty, three (3) years parts and on-site labor"


def build_northwind():
    # Planted: SCP-05 start-up is excluded in note 5, while the cover text claims the full scope.
    table, total = price_table(
        [
            ("SCP-01", SWBD1, 182_000),
            ("SCP-02", SWBD2, 96_000),
            ("SCP-03", TEST, 8_500),
            ("SCP-04", FREIGHT, 12_000),
            ("SCP-06", WARRANTY, 14_000),
        ]
    )
    assert total == 312_500
    p1 = letterhead("Northwind Electrical Supply", "NES-1012") + [
        p(
            "Northwind Electrical Supply is pleased to submit this proposal, which covers the complete "
            "scope of Section 26 24 13 for Package PKG-ELEC-01."
        ),
        table,
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 16 weeks from purchase order release to delivery on site."),
        p("<b>Price validity:</b> Prices are firm for 60 calendar days from the bid date."),
        p("Please read the notes and clarifications on the following page, which form part of this proposal."),
    ]
    p2 = [
        p("NOTES AND CLARIFICATIONS", H2),
        p("1. All prices are in US dollars.", SMALL),
        p(
            "2. Shop drawings and product data will be submitted within 14 calendar days of purchase order award.",
            SMALL,
        ),
        p("3. Payment terms: 20% with order, 70% on delivery, 10% on energization.", SMALL),
        p("4. Changes to the scope require a written change order before any price adjustment.", SMALL),
        p(
            "5. Field start-up, torque verification, insulation resistance testing and energization support "
            "are to be performed by others and are not included in this proposal.",
            SMALL,
        ),
        p("6. Equipment is shipped in transport sections as shown on the approved shop drawings.", SMALL),
    ]
    make_doc("bid_northwind.pdf", "Northwind Electrical Supply - Bid NES-1012 - FICTIONAL SAMPLE", [p1, p2])


def build_pinecrest():
    # Planted: 30-day validity plus a metals surcharge clause (spec 1.2 requires 60 days, no surcharge).
    # Lead time 20 weeks is longer than the spec's 18 weeks.
    table, total = price_table(
        [
            ("SCP-01", SWBD1, 188_000),
            ("SCP-02", SWBD2, 99_000),
            ("SCP-03", TEST, 9_000),
            ("SCP-04", FREIGHT, 11_500),
            ("SCP-05", STARTUP, 19_500),
            ("SCP-06", WARRANTY, 15_000),
        ]
    )
    assert total == 342_000
    p1 = letterhead("Pinecrest Power Systems", "PPS-2209") + [
        p("Pinecrest Power Systems offers the equipment and services below in accordance with Section 26 24 13."),
        table,
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 20 weeks from purchase order release to delivery on site."),
        p("<b>Payment terms:</b> Net 30 days from each invoice."),
        p("Price validity and other commercial terms are stated on the following page."),
    ]
    p2 = [
        p("COMMERCIAL TERMS OF THIS BID", H2),
        p("1. Prices are held firm for thirty (30) calendar days from the bid date.", SMALL),
        p(
            "2. Metals surcharge: the price of copper busbars and steel enclosures is subject to the published "
            "copper and steel surcharge in effect on the date of shipment.",
            SMALL,
        ),
        p("3. Shop drawings will be submitted within 14 calendar days of purchase order award.", SMALL),
        p("4. Factory witness tests are scheduled once the Owner confirms attendance.", SMALL),
        p("5. Changes to the scope require a written change order.", SMALL),
    ]
    make_doc("bid_pinecrest.pdf", "Pinecrest Power Systems - Bid PPS-2209 - FICTIONAL SAMPLE", [p1, p2])


def build_alderwood():
    # Planted: SCP-06 extended warranty is never mentioned anywhere in this bid.
    table, total = price_table(
        [
            ("SCP-01", SWBD1, 191_000),
            ("SCP-02", SWBD2, 101_000),
            ("SCP-03", TEST, 10_000),
            ("SCP-04", FREIGHT, 13_000),
            ("SCP-05", STARTUP, 21_000),
        ]
    )
    assert total == 336_000
    p1 = letterhead("Alderwood Switchgear Co.", "ASC-0318") + [
        p("Alderwood Switchgear Co. submits this bid for the switchboards required under Section 26 24 13."),
        table,
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 15 weeks from purchase order release to delivery on site."),
        p("<b>Price validity:</b> This bid is valid for 90 calendar days from the bid date."),
        p("<b>Payment terms:</b> 20% with order, 70% on shipment, 10% on energization."),
    ]
    p2 = [
        p("GENERAL NOTES", H2),
        p("1. All prices are in US dollars.", SMALL),
        p("2. Shop drawings will be submitted within 14 calendar days of purchase order award.", SMALL),
        p("3. Factory witness testing can be scheduled in any week once shop drawings are approved.", SMALL),
        p("4. Changes to the scope require a written change order.", SMALL),
    ]
    make_doc("bid_alderwood.pdf", "Alderwood Switchgear Co. - Bid ASC-0318 - FICTIONAL SAMPLE", [p1, p2])


def grid(rows, widths):
    """Table with a header row; every cell wraps."""
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
            ]
        )
    )
    return t


def build_spec():
    # Same content as the team spec; internal "Context & Purpose" notes and role labels removed.
    p1 = [
        p("Section 26 24 13 - Low-Voltage Switchboards", H1),
        p("Package ID: PKG-ELEC-01 | Project: Data Center Build - Phase 1 | Revision: Rev 0 (Baseline)", SMALL),
        p(
            "Fictional sample specification. Adapted in structure from public UFGS Division 26 electrical "
            "specifications (WBDG); all company names and project identifiers are fictional.",
            SMALL,
        ),
        p("1. General and Commercial Scope Requirements", H2),
        p(
            "1.1 <b>Package Summary:</b> Furnish, factory-test, deliver, unload, and commission two (2) dead-front, "
            "freestanding indoor low-voltage power distribution switchboards for Data Center Hall A under Package "
            "PKG-ELEC-01."
        ),
        grid(
            [
                ["Scope ID", "Required Scope Item", "Mandatory Commercial and Execution Requirement"],
                [
                    "SCP-01",
                    "Main Switchboard (SWBD-01)",
                    "Complete 2000 A main distribution switchboard assembly with all busbars, main circuit breaker, "
                    "feeder breakers, and integrated metering per Section 2.",
                ],
                [
                    "SCP-02",
                    "Distribution Switchboard (SWBD-02)",
                    "Complete 800 A mechanical utility switchboard assembly with main breaker, feeder breakers, "
                    "and metering per Section 2.",
                ],
                [
                    "SCP-03",
                    "Factory Witness Testing",
                    "Full ANSI/IEEE C37.20.1 routine production tests plus witnessed functional trip-unit injection "
                    "testing at manufacturer facility prior to shipment.",
                ],
                [
                    "SCP-04",
                    "Freight, Rigging and Unloading",
                    "FOB Destination delivery to project site receiving dock, including crane/forklift unloading "
                    "and rigging onto designated concrete housekeeping pads.",
                ],
                [
                    "SCP-05",
                    "Field Start-Up and Commissioning",
                    "On-site manufacturer field engineer for torque verification, insulation resistance testing, "
                    "breaker curve programming, and energization support.",
                ],
                [
                    "SCP-06",
                    "Extended Warranty",
                    "Minimum three (3) years parts and on-site labor warranty commencing from date of substantial "
                    "completion and system energization.",
                ],
            ],
            [0.75 * inch, 1.75 * inch, 4.1 * inch],
        ),
        Spacer(1, 6),
        p(
            "1.2 <b>Commercial Bidding Rules:</b> All vendor proposals shall hold firm pricing for a minimum of "
            "60 calendar days from bid submission without copper or steel surcharge escalation clauses. Quoted "
            "lead times shall reflect total calendar weeks from Purchase Order release to delivery on site."
        ),
    ]
    p2 = [
        p("2. Technical Requirements - Item SWBD-01 (2000 A Main Switchboard)", H2),
        p(
            "2.1 <b>Technical Requirements:</b> Supplier submittals for Item SWBD-01 must explicitly demonstrate "
            "compliance with every parameter below. Any omitted rating shall be classified as Missing; any value "
            "failing the operator threshold shall be classified as Deviates."
        ),
        grid(
            [
                ["Req ID", "Parameter", "Operator", "Required Value and Unit", "Compliance Notes"],
                [
                    "REQ-2.1.1",
                    "Nominal System Voltage",
                    "==",
                    "480Y/277 VAC, 3-Phase, 4-Wire",
                    "60 Hz grounded wye system",
                ],
                ["REQ-2.1.2", "Main Bus Continuous Rating", ">=", "2000 A", "Continuous at 40 C ambient"],
                [
                    "REQ-2.1.3",
                    "Short-Circuit Withstand Rating (SCCR)",
                    ">=",
                    "65 kAIC",
                    "Symmetrical RMS at 480 VAC; safety-critical rating",
                ],
                ["REQ-2.1.4", "Busbar Material", "includes", "Silver-plated copper", "Aluminum busbars prohibited"],
                ["REQ-2.1.5", "Enclosure Rating", "==", "NEMA Type 1", "Indoor freestanding heavy-gauge steel"],
                ["REQ-2.1.6", "Safety Listing Standard", "includes", "UL 891", "Explicit UL 891 label required"],
                [
                    "REQ-2.1.7",
                    "Arc-Flash Mitigation",
                    "includes",
                    "Optical arc-flash relay",
                    "Must include optical sensors + zone-selective interlocking",
                ],
                [
                    "REQ-2.1.8",
                    "Seismic Qualification",
                    ">=",
                    "1.50 g (S_DS)",
                    "IBC seismic certification with explicit S_DS value in g",
                ],
                [
                    "REQ-2.1.9",
                    "Revenue-Grade Metering",
                    "includes",
                    "Modbus TCP/IP meter",
                    "0.2% accuracy class integrated digital meter",
                ],
            ],
            [0.8 * inch, 1.45 * inch, 0.7 * inch, 1.6 * inch, 2.05 * inch],
        ),
        p("3. Technical Requirements - Item SWBD-02 (800 A Distribution Switchboard)", H2),
        p(
            "3.1 <b>Technical Requirements:</b> Supplier submittals for Item SWBD-02 shall conform to all "
            "requirements of Section 2.1 except as modified below:"
        ),
        p(
            "- REQ-3.1.1 <b>Main Bus Continuous Rating:</b> Minimum 800 A continuous at 40 C ambient, "
            "480Y/277 VAC, 3-Phase, 4-Wire, 60 Hz."
        ),
        p("- REQ-3.1.2 <b>Short-Circuit Withstand Rating (SCCR):</b> Minimum 65 kAIC symmetrical RMS at 480 VAC."),
        p(
            "- REQ-3.1.3 <b>Listing and Construction:</b> UL 891 listed, silver-plated copper busbars, NEMA Type 1 "
            "indoor enclosure, Modbus TCP/IP power meter, and seismic qualification S_DS >= 1.50 g."
        ),
    ]
    p3 = [
        p("4. Submittal and Delivery Schedule Milestones", H2),
        p(
            "4.1 <b>Submittal Review:</b> Certified shop drawings and product data sheets for SWBD-01 and SWBD-02 "
            "shall be submitted within 14 calendar days of Purchase Order award. Any submittal marked Revise and "
            "Resubmit adds a mandatory 2-week engineering re-review cycle prior to factory release."
        ),
        p(
            "4.2 <b>Required On-Site Delivery:</b> Complete package PKG-ELEC-01 must arrive at the job site no "
            "later than 18 weeks after Notice to Proceed to preserve critical-path electrical room energization."
        ),
    ]
    make_doc(
        "spec.pdf",
        "PKG-ELEC-01 - Section 26 24 13 Low-Voltage Switchboards - FICTIONAL SAMPLE",
        [p1, p2, p3],
        out_dir=Path(__file__).parent,
    )


if __name__ == "__main__":
    build_spec()
    build_northwind()
    build_pinecrest()
    build_alderwood()
    print("Wrote spec.pdf and bids/bid_northwind.pdf, bid_pinecrest.pdf, bid_alderwood.pdf")
