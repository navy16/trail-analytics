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

## Trailboard — dashboard & planificateur de course

Application web locale (Strava + RunMotion Coach) : suivi des performances, profil forces/faiblesses
(vitesse, endurance, montée, descente, résistance, régularité, volume), charge d'entraînement
(CTL/ATL/TSB) et planificateur de course calibré sur tes propres courses.

```bash
pip install -r requirements.txt
python extract_strava.py             # met à jour seeds/strava_activities.csv
python -m trailboard serve           # build + http://localhost:8000
```

- `python -m trailboard build --as-of 2026-07-12` : fige la date de référence.
- RunMotion Coach : dépose CSV/GPX/TCX dans `imports/runmotion/` (voir le README du dossier).
- Descente précise : `python extract_strava_streams.py --limit 80` (relancer par lots, limite API Strava).
- Définitions mathématiques de chaque indicateur : onglet **Méthodologie** (repères modifiables dans `trailboard/config.py`).
- Tests : `pytest tests_py` et `node --test tests_js/planner.test.js`.

Structure : `trailboard/` (analyses Python) · `web/` (UI statique, `js/planner.js` = moteur de course) · `models/` (dbt, inchangé).

## trailpacer (prototype)

```bash
pip install -r requirements-trailpacer.txt
python -m pytest tests
python -m trailpacer plan parcours.gpx --start 2026-10-02T17:30:00+02:00 --flat-pace 5:30 --vam 800 --temp 14
```

Voir `ROADMAP.md`.
