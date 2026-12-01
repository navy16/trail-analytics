# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Projet perso (en français : code, commentaires, commits, README) autour des données Strava d'un trailer. Trois couches partagent les mêmes données :

1. **Pipeline de données** : scripts d'extraction Strava + projet dbt (SQLite).
2. **`trailboard/` + `web/`** : dashboard local (profil forces/faiblesses, charge CTL/ATL/TSB, planificateur de course).
3. **`trailpacer/`** : prototype GPX → temps de passage (voir `ROADMAP.md` pour la direction produit et l'état des phases).

## Données Strava (point d'entrée de tout)

```powershell
python refresh_token.py        # access token Strava = 6 h ; réécrit .env (ACCESS + REFRESH token)
python extract_strava.py       # écrit seeds/strava_activities.csv (source unique pour dbt ET trailboard)
python extract_strava_streams.py --limit 80   # streams pour la descente précise (par lots : limite API)
python extract_streams.py --min-km 15 --limit 50   # streams seconde par seconde -> data/streams/<id>.csv
```

- Secrets dans `.env` (ignoré par git) : `STRAVA_CLIENT_ID`, `STRAVA_CLIENT_SECRET`, `STRAVA_ACCESS_TOKEN`, `STRAVA_REFRESH_TOKEN`. Tous les scripts appellent `load_dotenv(override=True)` : le `.env` doit **toujours** primer. Sans `override`, une variable d'environnement Windows périmée masque le token fraîchement renouvelé et donne un 401 `access_token invalid`.
- `seeds/strava_activities.csv` est versionné (c'est la donnée de référence). `data/` (SQLite, streams) et `web/data/dashboard.js` sont générés et ignorés.

## dbt (dbt-sqlite)

```powershell
dbt seed; dbt run              # seeds -> staging (views) -> marts (tables), DB : data/trail_analytics.db
dbt debug
```

`profiles.yml` est dans le repo (profil `trail_analytics`, `threads: 1` requis par SQLite). Les marts (`mart_activity_summary`, `mart_monthly_progress`, `mart_top_performances`) sont descriptifs ; `models/intermediate/` est vide. Le dashboard n'utilise **pas** dbt : il relit directement le CSV.

## Trailboard

```powershell
python -m trailboard serve [--port 8000] [--as-of 2026-07-12]   # build + http://localhost:8000
python -m trailboard build                                      # seulement web/data/dashboard.js
pytest tests_py                                                 # tests Python
node --test tests_js/planner.test.js                            # moteur de course JS
```

- Flux : `loaders.py` (CSV Strava + imports RunMotion Coach CSV/GPX/TCX déposés dans `imports/runmotion/`) → `metrics.py` / `profile.py` / `model.py` → `build.py` écrit `web/data/dashboard.js` → l'UI statique de `web/` le charge.
- Le planificateur de course existe **deux fois** : en Python (`trailboard/model.py`) et en JS (`web/js/planner.js`, testé par `tests_js`). Toute modification de la logique doit rester cohérente entre les deux.
- Seuils et repères modifiables dans `trailboard/config.py` ; leurs définitions sont affichées dans l'onglet « Méthodologie » de l'UI.

## trailpacer

```powershell
pip install -r requirements-trailpacer.txt
python -m pytest tests                                          # tests/test_trailpacer.py
python -m pytest tests/test_trailpacer.py::<nom_du_test>        # un seul test
python -m trailpacer plan parcours.gpx --start 2026-10-02T17:30:00+02:00 --flat-pace 5:30 --vam 800 --temp 14
```

Chaîne : `gpx.py` (lecture + rééchantillonnage grille 20 m) → `terrain.py` (pente, courbure, score de technicité, OSM Overpass) → `model.py` (`PersonalModel` : Minetti + marche active VAM, fatigue, nuit, chaleur) → `planner.py` (`plan`, `km_splits`, hauteur du soleil). Les paramètres du modèle sont des a priori physiologiques **non validés** : la validation doit se faire par course (leave-one-race-out), jamais par points tirés au hasard (voir `ROADMAP.md`).

## Pièges

- `tests/` est à la fois le `test-paths` de dbt et le dossier des tests trailpacer ; les tests Trailboard sont dans `tests_py/`.
- Dépendances séparées : `requirements.txt` (trailboard + dbt-sqlite) et `requirements-trailpacer.txt` (numpy/pandas/scipy).
- Branches : le travail se fait sur `trailpacer` ; seuls les commits fusionnés dans `main` comptent sur le profil GitHub.

## Objectif et manière de travailler
- Yvan apprend : analytics engineering (dbt) et agents IA. Explique chaque changement en français simple et définis tout terme technique nouveau.
- Direction : `trailpacer/` est le laboratoire (maths + modèle). `trailboard/` et `web/` sont une référence de comparaison : ne pas les modifier sans demande.
- Les données Strava (`seeds/`, `imports/`) contiennent des données personnelles : ne jamais les copier dans un commit ou un message.
- Ne jamais lire, afficher ou modifier `.env`. Ne jamais afficher un jeton ou un secret.
- Ne jamais lancer `git commit` ni `git push` : c'est Yvan qui commite.

## Tests
- Python : `python -m pytest -q tests tests_py`
- JavaScript (seulement si `web/` est touché) : `node --test tests_js/planner.test.js`

## Règle sur le modèle
- Toute hypothèse du modèle est consignée dans `docs/hypotheses.md` avec son domaine de validité et la façon de la tester.
- Tout changement de formule est d'abord validé par l'agent math-expert.