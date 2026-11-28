SELECT
  DATE_TRUNC(PARSE_DATE('%Y%m%d', event_date), ISOWEEK) AS week_start,
  device.category AS device,
  COUNTIF(event_name = 'view_item') AS product_view_events,
  COUNTIF(event_name = 'add_to_cart') AS add_to_cart_events
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20201129'
  AND device.category IN ('desktop', 'mobile')
  AND event_name IN ('view_item', 'add_to_cart')
GROUP BY week_start, device
ORDER BY week_start, device;