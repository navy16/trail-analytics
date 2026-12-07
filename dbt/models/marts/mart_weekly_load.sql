{{ config(materialized='table') }}

SELECT
    week_start,
    SUM(nb_activities) AS nb_activities,
    ROUND(SUM(distance_km),1) AS distance_km,
    ROUND(SUM(elevation_gain_m),0) AS elevation_gain_m,
    ROUND(SUM(hours),2) AS hours,
    SUM(km_effort) AS km_effort
FROM {{ ref('int_daily_load') }}
GROUP BY week_start
ORDER BY week_start