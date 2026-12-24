# Mary Zou | Data Analytics Portfolio

I use SQL and Python to analyze customer behavior and business performance, with a focus on technology and finance.

## Projects

### [Texas Electricity Demand Forecast](./electricity-forecast/README.md)

Forecast hourly Texas electricity demand a day ahead and scored it against the grid operator's own forecast. On 1,033 held-out days the model's error was 2.8%, against 2.1% for the operator and 8.1% for a last-week baseline. Showed that testing with actual instead of forecast weather, a common shortcut, would have hidden 78% of that gap. Blending the two forecasts beat the operator's alone. [Open the live dashboard](https://maryz222.github.io/data-analytics-portfolio/electricity-forecast/dashboard/).

### [Generative AI Exposure and Firm Performance](./genai-firm-performance/README.md)

Built a firm-level ChatGPT exposure index for 4,558 U.S. firms from Revelio job histories and Compustat in BigQuery. Showed with an event study that a significant negative difference-in-differences estimate on revenue growth came from trends that began before ChatGPT. Along the way, found and fixed a pipeline bug that had dropped 69% of the workforce data.

### [Industry Momentum: Costs, Overfitting and Decay](./industry-momentum/README.md)

Backtested 30 variants of an industry momentum strategy on 98 years of returns, using a lookahead-tested engine, drift-adjusted trading costs, a deflated Sharpe test and walk-forward selection. A net Sharpe ratio of 0.83 in the 1963–1995 discovery window fell to 0.21 after publication, and the returns carried no alpha beyond stock momentum.

### [Software Growth Quality: Adobe vs. Autodesk](./software-growth-quality/README.md)

Reconciled 18 financial figures against live SEC data and tested how an acquisition termination fee and changes in deferred revenue affected reported margins.

### [Google Merchandise Store Ecommerce Funnel](./ecommerce-funnel/README.md)

Followed 360,000 visits from product view to purchase in BigQuery. Found that product pages never recorded a cart add, which made the store's biggest apparent drop-off unreliable, and that first-time visitors reach payment in 48% of checkouts against 82% for returning ones. Recommended a fix and a sized A/B test. [Open the dashboard](https://maryz222.github.io/data-analytics-portfolio/ecommerce-funnel/dashboard/).
