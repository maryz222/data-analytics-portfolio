-- Does each type of page ever record an add_to_cart event? From November 16, when cart tracking resumed.
WITH events AS (
  SELECT
    event_name,
    ARRAY_LENGTH(items) AS item_count,
    REGEXP_REPLACE(
      (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_location' LIMIT 1),
      r'^https?://[^/]+|\?.*$', ''
    ) AS page
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201116' AND '20210131'
),
pages AS (
  SELECT
    page,
    COUNTIF(event_name = 'view_item') AS product_view_events,
    COUNTIF(event_name = 'view_item' AND item_count > 0) AS views_with_items,
    COUNTIF(event_name = 'add_to_cart') AS cart_events
  FROM events
  GROUP BY page
)
SELECT
  IF(views_with_items > 0, 'list or search page', 'product page') AS page_type,
  COUNT(*) AS pages,
  SUM(product_view_events) AS product_view_events,
  SUM(cart_events) AS cart_events
FROM pages
WHERE product_view_events > 0
GROUP BY page_type
ORDER BY page_type;
