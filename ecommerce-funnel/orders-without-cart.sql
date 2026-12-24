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
),
history AS (
  SELECT
    *,
    IFNULL(SUM(cart_events) OVER (
      PARTITION BY user_pseudo_id ORDER BY started_at ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ), 0) AS cart_events_so_far
  FROM sessions
)
-- Orders that had no recorded cart event, from November 16 when cart tracking resumed.
SELECT
  CASE WHEN NOT viewed THEN 'no product view' WHEN viewed_list THEN 'saw a list page' ELSE 'product pages only' END AS pages_seen,
  COUNT(*) AS sessions,
  COUNTIF(cart_events > 0) AS sessions_with_cart_event,
  COUNTIF(purchase_at IS NOT NULL) AS orders,
  COUNTIF(purchase_at IS NOT NULL AND cart_events = 0) AS orders_without_cart_event,
  COUNTIF(purchase_at IS NOT NULL AND cart_events_so_far = 0 AND visit_number = 1) AS first_visit_orders_without_cart_event
FROM history
WHERE week_start >= '2020-11-16'
GROUP BY pages_seen
ORDER BY sessions DESC;
