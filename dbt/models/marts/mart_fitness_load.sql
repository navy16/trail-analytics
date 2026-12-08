{{ config(materialized='table') }}

WITH RECURSIVE fitness AS (
    -- ancre : le premier jour
    SELECT day, km_effort AS charge, 0.023525 * km_effort AS ctl, 0.133122 * km_effort AS atl, 0.023525 * km_effort - 0.133122 * km_effort as tsb
    FROM {{ ref('int_daily_load') }}
    WHERE day = (SELECT MIN(day) FROM {{ ref('int_daily_load') }})

    UNION ALL

    -- étape : on construit le lendemain à partir de la ligne précédente (f)
    SELECT d.day, d.km_effort, f.ctl + 0.023525 * (d.km_effort - f.ctl) as ctl, f.ctl + 0.133122 * (d.km_effort - f.ctl) as atl, 0.023525 * (d.km_effort - f.ctl) - 0.133122 * (d.km_effort - f.ctl) as tsb
    FROM fitness f
    JOIN {{ ref('int_daily_load') }} d
      ON d.day = date(f.day, '+1 day')
)
SELECT * FROM fitness