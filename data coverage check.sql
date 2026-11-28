SELECT
  device.category AS device,
  event_name,
  COUNT(*) AS event_count,
  COUNTIF(
    user_pseudo_id IS NULL
    OR NOT EXISTS (
      SELECT 1
      FROM UNNEST(event_params) AS param
      WHERE param.key = 'ga_session_id'
        AND param.value.int_value IS NOT NULL
    )
  ) AS events_missing_session_key
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
  AND event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
GROUP BY device, event_name
ORDER BY device, event_name;