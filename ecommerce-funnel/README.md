# Where does the Google Merchandise Store lose orders?

[Back to portfolio](../README.md)

**Research question**  
Where do shoppers drop out between viewing a product and buying it, and what should the store fix first?

**Conclusion**  
The biggest apparent loss, between viewing a product and adding it to the cart, cannot be trusted. Product pages never recorded a cart add in 111,475 views. The checkout steps are recorded consistently, and there the loss is concentrated among first-time visitors: 48% of the checkouts they start reach payment, against 82% for returning visitors.

**[Open the interactive dashboard](https://maryz222.github.io/data-analytics-portfolio/ecommerce-funnel/dashboard/)** to filter by period, visitor, device and traffic source, and to plan the test.

## Recommendations

1. **Fix cart tracking on product pages first.** A third of orders (1,397 of 4,245) came from a session with no recorded cart add. Some of those shoppers may have filled the cart on an earlier visit, but 460 of the orders were placed on a first visit. Until this is fixed, do not redesign product pages because of the view-to-cart rate.
2. **Then test a simpler checkout for first-time visitors.** I would start by showing the full cost and delivery date before asking for details. Randomize by visitor and measure orders per started checkout. Detecting a rise from 33.5% to 38.5% takes about 2,900 checkouts, or 7 weeks at this traffic. At this volume, that rise would be worth about 235 orders and $14,000 over 11 weeks.
3. **Do not fund a mobile-only redesign.** Mobile shoppers finish 47.9% of the checkouts they start, against 45.9% on desktop.

## Findings

| From November 16, 2020 | Checkouts started | Reached payment | Became orders |
|---|---:|---:|---:|
| First-time visitors | 4,698 | 48.3% | 33.5% |
| Returning visitors | 4,387 | 82.1% | 60.9% |
| Desktop | 5,211 | 64.0% | 45.9% |
| Mobile | 3,669 | 65.5% | 47.9% |

**Product pages are a blind spot.** The store has 47 list or search pages and 487 product pages in this data. List and search pages recorded 58,539 cart adds, and product pages recorded none. Sessions that saw only product pages still placed 124 orders, so shoppers could buy. The likeliest explanation is missing tracking, though only the store team can confirm it.

**January's falling cart rate comes from the mix of pages.** The share of product-viewing sessions with a recorded cart add fell from 22.5% to 17.6% between the weeks of January 11 and January 25. Among sessions that saw a list page it moved only from 28.8% to 27.6%. Sessions with only product-page views grew from 22% to 36% of the total, and those can never show a cart add.

**Cart tracking also failed for two weeks.** From November 2 to 15 the source recorded no cart adds on any page, despite thousands of product views and 590 orders. The figures above start on November 16.

## Original device comparison

I first compared devices using an ordered funnel within a session, over the full period. These cart rates carry the tracking gaps described above.

| Step | Desktop | Mobile |
|---|---:|---:|
| Product view → add to cart | 18.53% | 18.93% |
| Add to cart → begin checkout | 35.83% | 36.39% |
| Begin checkout → purchase | 52.67% | 54.74% |
| Product view → purchase | 3.50% | 3.77% |

![Weekly product view-to-cart conversion for desktop and mobile](./weekly-view-to-cart.png)

## Limitations

- First-time and returning visitors differ in intent. The gap shows where to test, not how much a fix would gain.
- A visitor is a browser. Someone who clears cookies counts as first-time again.
- The data does not show what the checkout looked like, so the proposed change is a hypothesis. Watching a few recorded sessions first would sharpen it.
- The test size treats each checkout as a separate visitor, so a real test should run slightly longer.
- Google obscured parts of this public sample, so dollar amounts are illustrative.

Tools and source: BigQuery, SQL, and an obfuscated GA4 event export from the Google Merchandise Store covering November 2020 through January 2021. [Google’s dataset documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

## SQL queries

- [Cart events by page type](./product-page-check.sql) · [result](./results/product_page_check.csv)
- [Orders with no recorded cart event](./orders-without-cart.sql) · [result](./results/orders_without_cart.csv)
- [Dashboard data](./dashboard-data.sql) · [result](./results/dashboard_data.csv)
- [Ordered purchase funnel](./ordered-funnel.sql)
- [Weekly view-to-cart conversion](./weekly-view-to-cart.sql)
- [Event and session coverage](./data-coverage-check.sql)
- [Early-period raw-event check](./raw-event-check.sql)
