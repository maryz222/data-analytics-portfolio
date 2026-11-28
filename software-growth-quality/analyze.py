"""Reproduce the filing analysis and optionally reconcile SEC Company Facts."""

import argparse
import csv
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import json
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
TAGS = {
    "revenue_usd_m": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ),
    "operating_income_usd_m": ("OperatingIncomeLoss",),
    "operating_cash_flow_usd_m": ("NetCashProvidedByUsedInOperatingActivities",),
}


def read_rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def write_rows(name, rows):
    with (ROOT / name).open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def check_company_facts(filings, contact):
    reconciliation = []
    for cik in sorted({row["cik"] for row in filings}):
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"
        request = Request(url, headers={"User-Agent": contact})
        with urlopen(request, timeout=30) as response:
            facts = json.load(response)["facts"]["us-gaap"]
        for row in (item for item in filings if item["cik"] == cik):
            end = date.fromisoformat(row["period_end"])
            for metric, tags in TAGS.items():
                matches = []
                for tag in tags:
                    candidates = facts.get(tag, {}).get("units", {}).get("USD", [])
                    for fact in candidates:
                        if (
                            fact.get("form") == "10-K"
                            and fact["accn"] == row["accession"]
                            and fact["end"] == row["period_end"]
                            and fact.get("start")
                            and 360 <= (end - date.fromisoformat(fact["start"])).days <= 374
                        ):
                            matches.append((tag, fact["val"]))
                values = {value for _, value in matches}
                if len(values) != 1:
                    raise ValueError(f"Missing or conflicting facts for {cik}, {end}, {metric}: {matches}")
                api_usd = values.pop()
                api_millions = Decimal(api_usd) / 1_000_000
                displayed = api_millions.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                if displayed != int(row[metric]):
                    raise ValueError(f"Filing mismatch for {cik}, {end}, {metric}: {api_millions}")
                reconciliation.append({
                    "ticker": row["ticker"],
                    "period_end": end.isoformat(),
                    "accession": row["accession"],
                    "metric": metric,
                    "api_tags": "|".join(sorted({tag for tag, _ in matches})),
                    "api_usd": api_usd,
                    "filing_usd_m": row[metric],
                    "status": "match at filing precision",
                })
    write_rows("api_reconciliation.csv", reconciliation)


def analyze(filings):
    metrics = []
    previous_revenue = {}
    for filing in sorted(filings, key=lambda row: (row["ticker"], row["period_end"])):
        ticker = filing["ticker"]
        revenue = int(filing["revenue_usd_m"])
        old_revenue = previous_revenue.get(ticker)
        metrics.append({
            **filing,
            "revenue_growth_pct": round(100 * (revenue / old_revenue - 1), 4) if old_revenue else "",
            "operating_margin_pct": round(100 * int(filing["operating_income_usd_m"]) / revenue, 4),
            "ocf_margin_pct": round(100 * int(filing["operating_cash_flow_usd_m"]) / revenue, 4),
        })
        previous_revenue[ticker] = revenue
    write_rows("metrics.csv", metrics)

    bridge = read_rows("autodesk_cash_flow.csv")
    autodesk = {row["fiscal_year"]: row for row in filings if row["ticker"] == "ADSK"}
    for year in ("2025", "2026"):
        if sum(int(line[f"fy{year}_usd_m"]) for line in bridge) != int(autodesk[year]["operating_cash_flow_usd_m"]):
            raise ValueError(f"Autodesk FY{year} bridge does not tie to reported cash flow")
    for row in bridge:
        row["change_usd_m"] = int(row["fy2026_usd_m"]) - int(row["fy2025_usd_m"])
    write_rows("cash_flow_bridge.csv", bridge)

    adobe = next(row for row in filings if row["ticker"] == "ADBE" and row["fiscal_year"] == "2024")
    deferred_revenue = next(row["change_usd_m"] for row in bridge if row["line"] == "Deferred revenue")
    cases = [
        (adobe, "operating_income_usd_m", 1000, "Reverse Figma termination expense"),
        (adobe, "operating_cash_flow_usd_m", 1000, "Reverse Figma termination payment"),
        (autodesk["2026"], "operating_cash_flow_usd_m", -deferred_revenue, "Hold deferred revenue contribution at FY2025 level"),
    ]
    sensitivity = []
    for row, metric, adjustment, scenario in cases:
        reported = int(row[metric])
        revenue = int(row["revenue_usd_m"])
        sensitivity.append({
            "ticker": row["ticker"],
            "fiscal_year": row["fiscal_year"],
            "metric": metric,
            "scenario": scenario,
            "reported_usd_m": reported,
            "adjustment_usd_m": adjustment,
            "scenario_usd_m": reported + adjustment,
            "reported_margin_pct": round(100 * reported / revenue, 4),
            "scenario_margin_pct": round(100 * (reported + adjustment) / revenue, 4),
        })
    write_rows("sensitivity.csv", sensitivity)
    return metrics


def plot(metrics):
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    colors = {"ADBE": "#155A73", "ADSK": "#AA4825"}
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained", sharey=True)
    fig.suptitle("Adobe led on margin across all three fiscal-year pairs", fontweight="bold")
    for axis, field, title in zip(
        axes, ("operating_margin_pct", "ocf_margin_pct"),
        ("Operating margin", "Operating cash flow margin"),
    ):
        for ticker, color in colors.items():
            data = [row[field] for row in metrics if row["ticker"] == ticker]
            axis.plot(range(3), data, marker="o", linewidth=2, color=color, label=ticker)
            for index, value in enumerate(data):
                axis.annotate(f"{value:.1f}%", (index, value), xytext=(0, 8),
                              textcoords="offset points", ha="center", color=color)
        axis.set_title(title, loc="left")
        axis.set_xticks(range(3), ["FY23 / FY24", "FY24 / FY25", "FY25 / FY26"])
        axis.set_xlim(-0.24, 2.24)
        axis.set_ylim(0, 50)
        axis.yaxis.set_major_formatter(PercentFormatter())
        axis.grid(axis="y", alpha=0.22)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0].legend(loc="lower left", frameon=False, ncol=2)
    fig.savefig(ROOT / "margin-comparison.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sec-contact", help="Name and email to identify live SEC requests")
    parser.add_argument("--plot", action="store_true", help="Regenerate the PNG with matplotlib")
    args = parser.parse_args()
    filings = read_rows("filing_values.csv")
    metrics = analyze(filings)
    if args.plot:
        plot(metrics)
    if args.sec_contact:
        check_company_facts(filings, args.sec_contact)
    print(f"Computed {len(metrics)} annual observations and verified both Autodesk bridge totals.")


if __name__ == "__main__":
    main()
