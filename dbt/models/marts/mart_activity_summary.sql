{{ config(materialized='table') }}

SELECT
  type,
  COUNT(*) AS nb_activities,
  ROUND(SUM(distance_km), 1) AS total_distance_km,
  ROUND(AVG(distance_km), 2) AS avg_distance_km,
  ROUND(AVG(average_speed_kmh), 2) AS avg_speed_kmh,
  ROUND(SUM(elevation_gain_m), 0) AS total_elevation_m
FROM {{ ref('stg_strava_activities') }}
GROUP BY type