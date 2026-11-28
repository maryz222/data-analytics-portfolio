WITH events AS (
  SELECT
    user_pseudo_id,
    (
      SELECT param.value.int_value
      FROM UNNEST(event_params) AS param
      WHERE param.key = 'ga_session_id'
      LIMIT 1
    ) AS session_id,
    device.category AS device,
    event_name,
    event_timestamp
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND user_pseudo_id IS NOT NULL
),
views AS (
  SELECT
    user_pseudo_id,
    session_id,
    ARRAY_AGG(
      STRUCT(event_timestamp AS view_at, device)
      ORDER BY event_timestamp, device
      LIMIT 1
    )[OFFSET(0)] AS first_view
  FROM events
  WHERE event_name = 'view_item'
    AND session_id IS NOT NULL
  GROUP BY user_pseudo_id, session_id
),
carts AS (
  SELECT
    v.user_pseudo_id,
    v.session_id,
    v.first_view.device AS device,
    MIN(e.event_timestamp) AS cart_at
  FROM views AS v
  LEFT JOIN events AS e
    ON e.user_pseudo_id = v.user_pseudo_id
    AND e.session_id = v.session_id
    AND e.event_name = 'add_to_cart'
    AND e.event_timestamp > v.first_view.view_at
  GROUP BY 1, 2, 3
),
checkouts AS (
  SELECT
    c.user_pseudo_id,
    c.session_id,
    c.device,
    c.cart_at,
    MIN(e.event_timestamp) AS checkout_at
  FROM carts AS c
  LEFT JOIN events AS e
    ON e.user_pseudo_id = c.user_pseudo_id
    AND e.session_id = c.session_id
    AND e.event_name = 'begin_checkout'
    AND e.event_timestamp > c.cart_at
  GROUP BY 1, 2, 3, 4
),
purchases AS (
  SELECT
    c.user_pseudo_id,
    c.session_id,
    c.device,
    c.cart_at,
    c.checkout_at,
    MIN(e.event_timestamp) AS purchase_at
  FROM checkouts AS c
  LEFT JOIN events AS e
    ON e.user_pseudo_id = c.user_pseudo_id
    AND e.session_id = c.session_id
    AND e.event_name = 'purchase'
    AND e.event_timestamp > c.checkout_at
  GROUP BY 1, 2, 3, 4, 5
)
SELECT
  device,
  COUNT(*) AS product_view_sessions,
  COUNTIF(cart_at IS NOT NULL) AS add_to_cart_sessions,
  COUNTIF(checkout_at IS NOT NULL) AS checkout_sessions,
  COUNTIF(purchase_at IS NOT NULL) AS purchase_sessions,
  SAFE_DIVIDE(COUNTIF(cart_at IS NOT NULL), COUNT(*)) AS view_to_cart_rate,
  SAFE_DIVIDE(COUNTIF(checkout_at IS NOT NULL), COUNTIF(cart_at IS NOT NULL))
    AS cart_to_checkout_rate,
  SAFE_DIVIDE(COUNTIF(purchase_at IS NOT NULL), COUNTIF(checkout_at IS NOT NULL))
    AS checkout_to_purchase_rate
FROM purchases
WHERE device IN ('mobile', 'desktop')
GROUP BY device
ORDER BY device;
