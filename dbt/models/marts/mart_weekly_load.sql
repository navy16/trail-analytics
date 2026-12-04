{{ config(materialized='table') }}

SELECT
    week_start,
    COUNT(*) AS nb_activities,
    SUM(distance_km) AS distance_km,
    SUM(elevation_gain_m) AS elevation_gain_m,
    SUM(duration_seconds)/3600.0 AS hours,
    SUM(km_effort) AS km_effort
FROM {{ ref('int_activities_enriched') }}
GROUP BY week_start
ORDER BY week_start