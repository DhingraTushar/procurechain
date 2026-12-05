"""Builds the Scenario A (dev) documents for Bid Leveling.

Everything here is FICTIONAL sample data. Company names are invented and marked
as fictional on every page. No real product model numbers are used.

Run:  python data/scenario_a/build_pdfs.py
Needs: pip install reportlab
Writes: spec.pdf here, and the three bid PDFs into bids/
        (next to this script)
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = Path(__file__).parent
SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=SS["Heading1"], fontSize=14, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=SS["Heading2"], fontSize=11, spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("B", parent=SS["BodyText"], fontSize=10, leading=13, spaceAfter=4)
SMALL = ParagraphStyle("S", parent=SS["BodyText"], fontSize=8, leading=10, spaceAfter=2)
CELL = ParagraphStyle("C", parent=SS["BodyText"], fontSize=9, leading=11)


def p(text, style=BODY):
    return Paragraph(text, style)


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


def grid(rows, widths, header=True):
    # Wrap every text cell in a Paragraph so long text wraps inside its cell.
    rows = [[Paragraph(c, CELL) if isinstance(c, str) else c for c in r] for r in rows]
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8"))]
    t.setStyle(TableStyle(style))
    return t


def money(n):
    return f"{n:,.0f}"


# ----------------------------------------------------------------------------
# SPEC
# ----------------------------------------------------------------------------
def build_spec():
    banner = (
        "Sample specification section prepared for the Kaya AI Grand Challenge. "
        "Fictional project. Written in the general style of public facilities "
        "guide specifications; wording is original."
    )
    p1 = [
        p("SECTION 26 24 13 - LOW-VOLTAGE SWITCHBOARDS", H1),
        p("Project Meridian, Data Hall A (fictional project) | Package PKG-ELEC-01", SMALL),
        p(banner, SMALL),
        p("PART 1 - GENERAL", H2),
        p("1.1 SUMMARY", H2),
        p(
            "Furnish three (3) low-voltage main distribution switchboards for Data Hall A, "
            "designated SWBD-01, SWBD-02 and SWBD-03, complete with the services listed in 1.2."
        ),
        p("1.2 SCOPE OF SUPPLY", H2),
        p(
            "Bidders shall price each of the following scope items separately on the bid form "
            "in Part 4. An item that a bidder does not include shall be stated as an exclusion."
        ),
        grid(
            [
                ["Scope ID", "Scope item", "Description"],
                [
                    "SC-01",
                    "Switchboards",
                    "Supply of SWBD-01, SWBD-02 and SWBD-03 complete with "
                    "breakers, metering and accessories as described in Part 2.",
                ],
                [
                    "SC-02",
                    "Factory witness testing",
                    "Production tests on each switchboard, witnessed by the Owner's representative at the factory.",
                ],
                [
                    "SC-03",
                    "Delivery to site",
                    "Delivery of all three switchboards, unloaded and placed at the Data Hall A loading dock.",
                ],
                [
                    "SC-04",
                    "Start-up and commissioning",
                    "Manufacturer's field service to energize and commission each switchboard.",
                ],
                [
                    "SC-05",
                    "Operator training",
                    "One on-site training session of at least four (4) hours for the Owner's operations staff.",
                ],
                [
                    "SC-06",
                    "Documentation",
                    "Shop drawings, product data, operation and maintenance manuals, and as-built drawings.",
                ],
            ],
            [0.7 * inch, 1.6 * inch, 4.3 * inch],
        ),
        p("1.3 DELIVERY", H2),
        p(
            "Delivery to site shall be no later than twenty-six (26) weeks after award. Each bidder "
            "shall state its quoted lead time in weeks."
        ),
        p("1.4 BID REQUIREMENTS", H2),
        p(
            "Each bid shall state the price validity period, any escalation provisions, payment terms, "
            "and all exclusions and qualifications. A bid that takes exception to the scope in 1.2 "
            "shall list each exception explicitly."
        ),
    ]
    p2 = [
        p("PART 2 - PRODUCTS", H2),
        p("2.1 RATINGS AND CONSTRUCTION", H2),
        grid(
            [
                ["Parameter", "Requirement"],
                ["Main bus rating", "2000 A continuous"],
                ["System voltage", "480Y/277 V, 3-phase, 4-wire, 60 Hz"],
                ["Short-circuit current rating", "65 kA symmetrical at 480 V, minimum"],
                ["Bus material", "Copper, tin-plated"],
                ["Enclosure", "Indoor, NEMA 1"],
                ["Main device", "Draw-out, electronically tripped circuit breaker, 2000 A frame"],
                [
                    "Feeder devices",
                    "Minimum eight (8) feeder breakers per switchboard, ratings between 100 A and 800 A",
                ],
                ["Metering", "Revenue-grade power meter on the main, communicating by Modbus TCP"],
                ["Surge protection", "Integral surge protective device, minimum 160 kA surge rating per phase"],
                ["Listing", "Listed to the applicable North American switchboard product standard"],
                ["Operating temperature", "0 to 40 degrees C, non-condensing"],
            ],
            [2.0 * inch, 4.6 * inch],
        ),
        Spacer(1, 6),
        p("2.2 MARKING", H2),
        p(
            "Each switchboard shall carry a permanent nameplate showing its designation "
            "(SWBD-01, SWBD-02 or SWBD-03), voltage, bus rating and short-circuit current rating."
        ),
    ]
    p3 = [
        p("PART 3 - EXECUTION", H2),
        p("3.1 FACTORY TESTING", H2),
        p(
            "Routine production tests shall be performed on every switchboard. The Owner's "
            "representative shall be given ten (10) working days' notice and may witness the tests."
        ),
        p("3.2 START-UP AND COMMISSIONING", H2),
        p(
            "A factory-trained field service representative shall inspect the installation, "
            "perform pre-energization checks, energize each switchboard and record the results."
        ),
        p("3.3 TRAINING", H2),
        p("Training shall cover operation, safe isolation, breaker racking and routine maintenance."),
        p("3.4 DOCUMENTATION", H2),
        p(
            "Shop drawings shall be submitted for approval before manufacture. Final "
            "operation and maintenance manuals and as-built drawings shall be delivered with the equipment."
        ),
        p("PART 4 - BID FORM", H2),
        p(
            "Bidders shall provide a price for each of SC-01 to SC-06, a total price, the quoted lead "
            "time in weeks, the price validity period, and a list of exclusions and qualifications."
        ),
    ]
    make_doc("spec.pdf", "Section 26 24 13 - Package PKG-ELEC-01 - FICTIONAL SAMPLE", [p1, p2, p3])


# ----------------------------------------------------------------------------
# BIDS
# ----------------------------------------------------------------------------
def price_table(rows, total):
    data = [["Scope ID", "Description", "Qty", "Unit price (USD)", "Amount (USD)"]]
    for r in rows:
        data.append(r)
    data.append(["", "<b>TOTAL BID PRICE</b>", "", "", f"<b>{money(total)}</b>"])
    return grid(data, [0.7 * inch, 3.0 * inch, 0.5 * inch, 1.2 * inch, 1.2 * inch])


def swbd_rows(unit):
    return [
        ["SC-01", f"Switchboard SWBD-0{i}, 2000 A, 480Y/277 V, 65 kA", "1", money(unit), money(unit)] for i in (1, 2, 3)
    ]


def bid_letterhead(name, bid_no):
    return [
        p(f"{name} (FICTIONAL COMPANY - SAMPLE DATA)", H1),
        p(f"Bid No. {bid_no} | Date: 12 October 2026", SMALL),
        p(
            "To: Project Meridian procurement team | Package PKG-ELEC-01 | Low-voltage switchboards SWBD-01 to SWBD-03",
            SMALL,
        ),
    ]


def build_harborline():
    unit = 128_000
    rows = swbd_rows(unit) + [
        ["SC-02", "Factory witness testing, three switchboards", "1", "9,500", "9,500"],
        ["SC-03", "Delivery to site, Data Hall A loading dock", "1", "15,000", "15,000"],
        ["SC-05", "Operator training, one on-site session of 4 hours", "1", "5,500", "5,500"],
        ["SC-06", "Documentation: shop drawings, manuals, as-built drawings", "1", "Included", "Included"],
    ]
    total = 3 * unit + 9_500 + 15_000 + 5_500
    assert total == 414_000
    p1 = bid_letterhead("HARBORLINE ELECTRICAL SUPPLY", "HES-0417") + [
        p(
            "We are pleased to offer the equipment described in Section 26 24 13 for the above "
            "project. Our bid covers the supply described in the specification."
        ),
        price_table(rows, total),
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 22 weeks after award."),
        p("<b>Price validity:</b> This bid is valid for 60 days from the bid date."),
        p("<b>Payment terms:</b> 30% with order, 60% on shipment, 10% on energization."),
        p("Please see the notes and clarifications on the following page."),
    ]
    p2 = [
        p("NOTES AND CLARIFICATIONS", H2),
        p("1. All prices are in US dollars.", SMALL),
        p(
            "2. Warranty is twelve (12) months from energization or eighteen (18) months from shipment, "
            "whichever occurs first.",
            SMALL,
        ),
        p("3. Shop drawings will be submitted within four (4) weeks of award.", SMALL),
        p(
            "4. Changes to the scope or the specification require a written change order before any price adjustment.",
            SMALL,
        ),
        p(
            "5. Switchboards are shipped in transport sections not exceeding the size limits "
            "stated in the shop drawings.",
            SMALL,
        ),
        p(
            "6. Start-up, field testing and commissioning of the equipment are by others and are not "
            "included in this price.",
            SMALL,
        ),
        p("7. Seller's standard terms and conditions apply except where stated in this bid.", SMALL),
        p("8. Training sessions are scheduled by mutual agreement at least four weeks in advance.", SMALL),
    ]
    make_doc("bids/bid_harborline.pdf", "Harborline Electrical Supply - Bid HES-0417 - FICTIONAL SAMPLE", [p1, p2])


def build_pinecrest():
    unit = 135_000
    rows = swbd_rows(unit) + [
        ["SC-02", "Factory witness testing, three switchboards", "1", "8,000", "8,000"],
        ["SC-03", "Delivery to site, Data Hall A loading dock", "1", "14,000", "14,000"],
        ["SC-04", "Start-up and commissioning, three switchboards", "1", "21,000", "21,000"],
        ["SC-05", "Operator training, one on-site session of 4 hours", "1", "6,000", "6,000"],
        ["SC-06", "Documentation: shop drawings, manuals, as-built drawings", "1", "Included", "Included"],
    ]
    total = 3 * unit + 8_000 + 14_000 + 21_000 + 6_000
    assert total == 454_000
    p1 = bid_letterhead("PINECREST POWER SYSTEMS", "PPS-2209") + [
        p("Pinecrest Power Systems offers the equipment and services below in accordance with Section 26 24 13."),
        price_table(rows, total),
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 24 weeks after award."),
        p("<b>Payment terms:</b> Net 30 days from each invoice."),
        p("Price validity and other terms are stated on the following page."),
    ]
    p2 = [
        p("TERMS AND CONDITIONS OF THIS BID", H2),
        p("1. Warranty is twelve (12) months from energization.", SMALL),
        p(
            "2. Price validity and escalation: prices are held for fifteen (15) calendar days from "
            "the bid date. For awards made after that date, prices are subject to adjustment for "
            "changes in the published copper index, up to a maximum of 6% of the total bid price.",
            SMALL,
        ),
        p("3. Shop drawings will be submitted within three (3) weeks of award.", SMALL),
        p("4. Factory witness tests are scheduled once the Owner confirms attendance.", SMALL),
        p(
            "5. Site access, power and a clear working area for the field service representative "
            "are to be provided by others.",
            SMALL,
        ),
        p("6. Changes to the scope require a written change order.", SMALL),
    ]
    make_doc("bids/bid_pinecrest.pdf", "Pinecrest Power Systems - Bid PPS-2209 - FICTIONAL SAMPLE", [p1, p2])


def build_alderwood():
    unit = 141_000
    rows = swbd_rows(unit) + [
        ["SC-02", "Factory witness testing, three switchboards", "1", "10,000", "10,000"],
        ["SC-03", "Delivery to site, Data Hall A loading dock", "1", "16,000", "16,000"],
        ["SC-04", "Start-up and commissioning, three switchboards", "1", "22,500", "22,500"],
        ["SC-06", "Documentation: shop drawings, manuals, as-built drawings", "1", "Included", "Included"],
    ]
    total = 3 * unit + 10_000 + 16_000 + 22_500
    assert total == 471_500
    p1 = bid_letterhead("ALDERWOOD SWITCHGEAR CO.", "ASC-0318") + [
        p(
            "Alderwood Switchgear Co. is pleased to submit this bid for the switchboards "
            "required under Section 26 24 13."
        ),
        price_table(rows, total),
        Spacer(1, 8),
        p("<b>Quoted lead time:</b> 18 weeks after award."),
        p("<b>Price validity:</b> This bid is valid for 90 days from the bid date."),
        p("<b>Payment terms:</b> 20% with order, 70% on shipment, 10% on energization."),
    ]
    p2 = [
        p("GENERAL NOTES", H2),
        p("1. All prices are in US dollars.", SMALL),
        p("2. Warranty is twelve (12) months from energization.", SMALL),
        p(
            "3. Operation and maintenance manuals are provided in electronic form with the "
            "shipment; shop drawings are submitted within five (5) weeks of award.",
            SMALL,
        ),
        p("4. Factory witness testing can be scheduled in any week once shop drawings are approved.", SMALL),
        p("5. Changes to the scope require a written change order.", SMALL),
        p("6. Alderwood's standard terms of sale apply except where stated in this bid.", SMALL),
    ]
    make_doc("bids/bid_alderwood.pdf", "Alderwood Switchgear Co. - Bid ASC-0318 - FICTIONAL SAMPLE", [p1, p2])


if __name__ == "__main__":
    build_spec()
    build_harborline()
    build_pinecrest()
    build_alderwood()
    print("Wrote spec.pdf, bid_harborline.pdf, bid_pinecrest.pdf, bid_alderwood.pdf in", OUT)
