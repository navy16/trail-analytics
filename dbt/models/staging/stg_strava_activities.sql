{{ config(materialized='view') }}

SELECT
  activity_id,
  name,
  type,
  distance_km,
  duration_seconds,
  elevation_gain_m,
  date,
  start_time,
  average_speed_kmh,
  max_speed_kmh,
  kudos_count,
  location_country,
  -- Colonnes calculées
  ROUND(duration_seconds / 3600.0, 2) AS duration_hours,
  ROUND(elevation_gain_m / distance_km, 2) AS gradient_percent
FROM {{ ref('strava_activities') }}
WHERE distance_km > 0