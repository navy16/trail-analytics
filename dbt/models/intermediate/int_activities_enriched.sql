{{ config(materialized='table') }}

SELECT
    activity_id,
    name,
    type,
    distance_km,
    duration_seconds,
    date,
    elevation_gain_m,
    date(date, '-6 days', 'weekday 1') as week_start,
    distance_km + elevation_gain_m / 100.0 AS km_effort 
FROM {{ ref('stg_strava_activities') }}