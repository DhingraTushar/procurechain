"""Builds the three Scenario A (dev) bids for Bid Leveling.

The spec (spec.pdf) is the team's shared document; it is not generated here.
The bids answer that spec: scope items SCP-01 to SCP-06, items SWBD-01 and SWBD-02.

Everything here is FICTIONAL sample data. Company names are invented and marked
as fictional on every page. No real product model numbers are used.

Run:  python data/scenario_a/build_pdfs.py      (needs: pip install reportlab)
Writes: bids/bid_northwind.pdf, bids/bid_pinecrest.pdf, bids/bid_alderwood.pdf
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


def make_doc(filename, footer_label, pages):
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
    OUT.mkdir(exist_ok=True)
    SimpleDocTemplate(
        str(OUT / filename),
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


if __name__ == "__main__":
    build_northwind()
    build_pinecrest()
    build_alderwood()
    print("Wrote bid_northwind.pdf, bid_pinecrest.pdf, bid_alderwood.pdf in", OUT)
