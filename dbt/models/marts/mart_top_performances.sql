{{ config(materialized='table') }}

WITH ranked_activities AS (
  SELECT
    distance_km,
    name,
    date,
    type,
    duration_hours,
    average_speed_kmh,
    elevation_gain_m,
    ROW_NUMBER() OVER (
      PARTITION BY ROUND(distance_km, 0)
      ORDER BY average_speed_kmh DESC
    ) AS speed_rank
  FROM {{ ref('stg_strava_activities') }}
)

SELECT
  ROUND(distance_km, 0) AS distance_category_km,
  type,
  name AS best_run_name,
  date AS best_run_date,
  average_speed_kmh AS best_speed_kmh,
  duration_hours,
  elevation_gain_m
FROM ranked_activities
WHERE speed_rank = 1