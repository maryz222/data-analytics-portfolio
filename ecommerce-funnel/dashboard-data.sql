-- One row per session. Events are grouped by user and GA4 session ID.
WITH events AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id' LIMIT 1) AS session_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_number' LIMIT 1) AS visit_number,
    event_name,
    event_timestamp,
    PARSE_DATE('%Y%m%d', event_date) AS event_day,
    device.category AS device,
    traffic_source.medium AS medium,
    ARRAY_LENGTH(items) AS item_count,  -- list pages send several items, product pages send none
    ecommerce.purchase_revenue_in_usd AS revenue
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND user_pseudo_id IS NOT NULL
),
sessions AS (
  SELECT
    user_pseudo_id,
    session_id,
    MIN(event_timestamp) AS started_at,
    DATE_TRUNC(MIN(event_day), ISOWEEK) AS week_start,
    ANY_VALUE(device) AS device,
    ANY_VALUE(medium) AS medium,
    MIN(visit_number) AS visit_number,
    COUNTIF(event_name = 'view_item') > 0 AS viewed,
    COUNTIF(event_name = 'view_item' AND item_count > 0) > 0 AS viewed_list,
    COUNTIF(event_name = 'add_to_cart') AS cart_events,
    MIN(IF(event_name = 'begin_checkout', event_timestamp, NULL)) AS checkout_at,
    COUNTIF(event_name = 'add_payment_info') > 0 AS reached_payment,
    MAX(IF(event_name = 'purchase', event_timestamp, NULL)) AS purchase_at,
    MAX(IF(event_name = 'purchase', revenue, NULL)) AS revenue
  FROM events
  WHERE session_id IS NOT NULL
  GROUP BY user_pseudo_id, session_id
)
-- Counts behind the dashboard, by week, device, visitor type and first traffic source.
SELECT
  week_start,
  device,
  IF(visit_number = 1, 'new', 'returning') AS visitor,
  CASE medium WHEN 'organic' THEN 'Organic search' WHEN '(none)' THEN 'Direct' WHEN 'referral' THEN 'Referral'
    WHEN 'cpc' THEN 'Paid search' ELSE 'Other or hidden' END AS source,
  COUNT(*) AS sessions,
  COUNTIF(viewed) AS viewed,
  COUNTIF(viewed AND cart_events > 0) AS viewed_and_carted,
  COUNTIF(viewed_list) AS viewed_list,
  COUNTIF(viewed_list AND cart_events > 0) AS viewed_list_and_carted,
  COUNTIF(checkout_at IS NOT NULL) AS checkouts,
  COUNTIF(checkout_at IS NOT NULL AND reached_payment) AS reached_payment,
  COUNTIF(purchase_at > checkout_at) AS orders,
  ROUND(SUM(IF(purchase_at > checkout_at, revenue, 0)), 2) AS revenue
FROM sessions
WHERE device IN ('desktop', 'mobile', 'tablet')
GROUP BY week_start, device, visitor, source
ORDER BY week_start, device, visitor, source;
