{{ config(materialized='table') }}

WITH RECURSIVE bornes AS (
    SELECT
        MIN(date(date)) as premier_jour,
        MAX(date(date)) as dernier_jour
    FROM {{ ref('int_activities_enriched') }}
),
calendar AS (
    SELECT premier_jour AS day
    FROM bornes
    UNION ALL
    SELECT date(calendar.day, '+1 day')
    FROM calendar, bornes
    WHERE calendar.day < bornes.dernier_jour
)
SELECT day FROM calendar