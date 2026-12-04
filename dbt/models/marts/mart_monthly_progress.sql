{{ config(materialized='table') }}

WITH monthly_stats AS (
  SELECT
    strftime('%Y-%m', date) AS month,
    COUNT(*) AS nb_activities,
    SUM(distance_km) AS total_distance_km,
    ROUND(AVG(average_speed_kmh), 2) AS avg_speed_kmh,
    ROUND(AVG(elevation_gain_m), 0) AS avg_elevation_m,
    MAX(distance_km) AS max_distance_km
  FROM {{ ref('stg_strava_activities') }}
  GROUP BY month
)

SELECT * FROM monthly_stats
ORDER BY month DESC