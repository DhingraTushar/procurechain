"""MCP server exposing the specialists as tools.

python -m procure.server
npx @modelcontextprotocol/inspector python -m procure.server
"""

from fastmcp import FastMCP

from procure import pipeline
from procure.specialists import bid_leveling, delivery_risk, submittal_compliance

mcp = FastMCP("procurechain")


@mcp.tool()
def level_bids(package_id: str, spec_pdf: str, bid_pdfs: list[str]) -> dict:
    """Level three or more bids for one package against its spec.

    Puts the bids on a common scope, flags exclusions and conditions, adds
    labelled plug costs for missing scope and recommends an award. Every
    finding cites a page. summary.award_items feeds assess_delivery_risk.
    """
    return bid_leveling.run(package_id, spec_pdf, bid_pdfs).model_dump()


@mcp.tool()
def check_submittal(
    package_id: str,
    item_id: str,
    spec_pdf: str,
    submittal_pdf: str,
    awarded_vendor: str | None = None,
) -> dict:
    """Check a supplier data sheet against the spec, one requirement at a time.

    Each requirement comes back as Complies, Deviates, Missing or Unclear with
    citations into both documents. summary.item_status feeds assess_delivery_risk.
    """
    return submittal_compliance.run(package_id, item_id, spec_pdf, submittal_pdf, awarded_vendor).model_dump()


@mcp.tool()
def assess_delivery_risk(
    package_id: str,
    schedule_csv: str,
    po_csv: str,
    bid_result: dict | None = None,
    submittal_results: list[dict] | None = None,
    as_of: str | None = None,
) -> dict:
    """Rank the items most likely to hold up the project.

    Joins the schedule with purchase orders (plus level_bids / check_submittal
    output if given), returns an arrival range and slack per item with
    suggested actions. Cites CSV rows. as_of (YYYY-MM-DD) is the status date
    of the schedule and POs; leave it out to use today.
    """
    return delivery_risk.run(package_id, schedule_csv, po_csv, bid_result, submittal_results, as_of=as_of).model_dump()


@mcp.tool()
def run_package_review(scenario_dir: str) -> dict:
    """Run all three specialists on a scenario folder and return the combined report."""
    return pipeline.run(scenario_dir)


if __name__ == "__main__":
    mcp.run()
