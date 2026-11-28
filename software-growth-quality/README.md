# Software growth quality | Adobe vs. Autodesk

**Research question**  
Which software company turned revenue into operating profit and cash more consistently across three fiscal years?

**Conclusion**  
Adobe had the stronger observed margin profile. It led on both GAAP operating margin and operating cash flow margin in all three fiscal-year pairs. Autodesk's 17.5% revenue growth in the last pair exceeded Adobe's 10.5%, and Autodesk's cash flow margin closed much of the gap. Its cash flow improvement was sensitive to the swing in deferred revenue, and Adobe's year-over-year rebound was amplified by a $1 billion payment in the prior year.

![Two line charts show Adobe ahead of Autodesk in operating margin and operating cash flow margin across all three fiscal-year pairs.](margin-comparison.png)

## Decision memo

**Use Adobe as the benchmark for reported margin performance.** In the latest pair, Adobe posted a 36.6% operating margin and a 42.2% operating cash flow margin, compared with 21.9% and 34.0% for Autodesk. Autodesk's operating margin was roughly flat year over year even as it reported faster revenue growth. Management describes a shift in sales incentives from reductions in revenue to operating costs under its new transaction model. This can raise reported growth and lower reported operating margin, so the reported rates have limits as evidence of underlying demand or efficiency. [Adobe Form 10-K, Items 7–8](https://www.sec.gov/Archives/edgar/data/796343/000079634326000003/adbe-20251128.htm) · [Autodesk Form 10-K, Items 7–8](https://www.sec.gov/Archives/edgar/data/769397/000076939726000015/adsk-20260131.htm)

**Test the Adobe rebound against its prior-year baseline.** Adobe's FY2025 operating margin rose from 31.3% to 36.6% and its cash flow margin rose from 37.5% to 42.2%. Reversing only the disclosed Figma termination expense and payment moves the FY2024 comparison margins to 36.0% and 42.1%. On that basis, both margin gains are under one percentage point. This single-item sensitivity preserves all other reported amounts. [Adobe Form 10-K, Items 7–8](https://www.sec.gov/Archives/edgar/data/796343/000079634326000003/adbe-20251128.htm)

**The strongest counterpoint is Autodesk's cash improvement.** Operating cash flow rose $845 million, from $1.607 billion to $2.452 billion. The change in the deferred-revenue line contributed $689 million to the year-over-year bridge. Other large movements included $422 million from deferred income taxes, $324 million from amortization of contract acquisition costs, and a $563 million offset from prepaid expenses and other assets. Holding the deferred-revenue contribution at its prior-year level produces an illustrative FY2026 cash flow margin of 24.5%, versus 26.2% in FY2025. This sensitivity changes one line and does not model linked effects on other accounts. Autodesk also disclosed that moving to annual billing on multiyear contracts affects when it collects cash. [Autodesk Form 10-K, Items 7–8](https://www.sec.gov/Archives/edgar/data/769397/000076939726000015/adsk-20260131.htm)

**Watch two metrics next quarter.** Track trailing-four-quarter GAAP operating margin for each company and Autodesk's trailing-four-quarter operating cash flow margin alongside the deferred-revenue contribution. A sustained Autodesk cash improvement across billing cycles, accompanied by better operating margins, would strengthen the case for convergence.

## Reported results

| Company | Fiscal year ended | Revenue ($M) | Growth YoY | Operating income ($M) | Operating margin | Operating cash flow ($M) | OCF margin |
|---|---|---:|---:|---:|---:|---:|---:|
| Adobe | Dec 1, 2023 | 19,409 | — | 6,650 | 34.3% | 7,302 | 37.6% |
| Adobe | Nov 29, 2024 | 21,505 | 10.8% | 6,741 | 31.3% | 8,056 | 37.5% |
| Adobe | Nov 28, 2025 | 23,769 | 10.5% | 8,706 | 36.6% | 10,031 | 42.2% |
| Autodesk | Jan 31, 2024 | 5,497 | — | 1,128 | 20.5% | 1,313 | 23.9% |
| Autodesk | Jan 31, 2025 | 6,131 | 11.5% | 1,354 | 22.1% | 1,607 | 26.2% |
| Autodesk | Jan 31, 2026 | 7,206 | 17.5% | 1,578 | 21.9% | 2,452 | 34.0% |

These are each company's three annual columns from the cited 10-Ks. The closest fiscal year ends are paired, which puts Autodesk roughly two months after Adobe. The companies have different product and channel mixes. Growth uses the preceding year in the sample. Operating margin is operating income divided by revenue, and OCF margin is operating cash flow divided by revenue. OCF excludes capital expenditure and reflects working capital and noncash adjustments. The comparison addresses operating performance and cash generation. It does not assess valuation.

## Reproduce the analysis

`python analyze.py` regenerates [metrics.csv](metrics.csv), [cash_flow_bridge.csv](cash_flow_bridge.csv), and [sensitivity.csv](sensitivity.csv) using Python's standard library. The bridge checks that each year's line items sum to the cash flow reported in the filing. With Matplotlib installed, `python analyze.py --plot` also regenerates the chart.

- [Filing values](filing_values.csv) records the company, fiscal period, accession number, and 18 figures transcribed from the consolidated income and cash flow statements.
- [API reconciliation](api_reconciliation.csv) records all 18 matches between the live SEC Company Facts values and the figures displayed in the filings.
- [Autodesk cash flow inputs](autodesk_cash_flow.csv) records the components of the operating cash flow bridge.
- [Analysis script](analyze.py) calculates growth, margins, and the disclosed-item sensitivities. Its optional live check, `python analyze.py --sec-contact "Your Name you@example.com"`, queries SEC Company Facts and reconciles each value at the filing's million-dollar display precision. It matches the exact 10-K accession, statement period end, USD units, and annual duration. Duplicate records with identical amounts collapse to one value. Conflicting values or missing matches stop the check. [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
