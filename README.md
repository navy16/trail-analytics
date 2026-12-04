# Trail Analytics

Analytics dbt project for tracking trail running performance and generating personalized training recommendations.

## Setup

```bash
pip install -r requirements.txt
dbt debug
dbt run
```

## Structure

- `models/staging/` — Raw data from Strava API
- `models/intermediate/` — Cleaned and enriched data
- `models/marts/` — Final analytics tables

## trailpacer (prototype)

```bash
pip install -r requirements-trailpacer.txt
python -m pytest tests
python -m trailpacer plan parcours.gpx --start 2026-10-02T17:30:00+02:00 --flat-pace 5:30 --vam 800 --temp 14
```

Voir `ROADMAP.md`.
