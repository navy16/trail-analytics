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