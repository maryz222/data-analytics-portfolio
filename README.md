Mary Zou | Data Analytics Portfolio
I use SQL to analyze customer behavior and business performance. I’m interested in analytics at the intersection of technology, finance, and business operations.
Featured project · Ecommerce funnel analysis
Where do shoppers drop off in the Google Merchandise Store?

I analyzed three months of Google Analytics event data in BigQuery to see where shoppers exited the purchase funnel and whether mobile shoppers had a harder time completing it.

What I found: The largest drop on both devices was between viewing a product and adding it to the cart. Mobile converted slightly better than desktop at every measured step. After excluding an early period with almost no recorded cart activity, 22.35% of mobile product-view sessions reached the cart, compared with 21.78% on desktop.

**Funnel results**

| Step | Desktop | Mobile |
|---|---:|---:|
| Product view → add to cart | 18.53% | 18.93% |
| Add to cart → begin checkout | 35.83% | 36.39% |
| Begin checkout → purchase | 52.67% | 54.74% |
| Product view → purchase | 3.50% | 3.77% |


Full-period results. The funnel follows events in order within a single session.

<img width="751" height="452" alt="image" src="https://github.com/user-attachments/assets/370df0d6-a58f-4d68-8080-94076463ba2d" />

**How I checked the data**

I grouped GA4 events into sessions and measured whether each session advanced to the next step in order. The weekly breakdown showed zero cart conversions on both devices during November 2–15. I checked the raw events and confirmed that the source recorded zero add_to_cart events during those two weeks despite thousands of product views. The reason is unknown. I recalculated the rates from November 16 onward, and the mobile lead remained under one percentage point.

**What I’d recommend**

Verify cart tracking first, then break down view-to-cart conversion by traffic channel and product category. That would help the ecommerce team identify where to investigate the largest funnel drop. The measured device gap provides little reason to prioritize a mobile-specific redesign.

Tools and source: BigQuery, SQL, and an obfuscated GA4 event export from the Google Merchandise Store covering November 2020 through January 2021. Google’s dataset documentation# data-analytics-portfolio
