{{ config(materialized='table') }}

SELECT
    day,
    date(day, '-6 days', 'weekday 1') as week_start,
    COUNT(date) AS nb_activities,
    SUM(coalesce(distance_km,0)) AS distance_km,
    SUM(coalesce(elevation_gain_m,0)) AS elevation_gain_m,
    SUM(coalesce(duration_seconds,0))/3600.0 AS hours,
    SUM(coalesce(km_effort,0)) AS km_effort
FROM {{ ref('int_calendar') }} AS c LEFT JOIN {{ ref('int_activities_enriched') }} AS a 
ON c.day = a.date
GROUP BY day
ORDER BY day