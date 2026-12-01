# Roadmap — du pipeline Strava au planificateur de course

Objectif : à partir d'un GPX, prédire des temps de passage réalistes en tenant compte du terrain,
de la fatigue, du jour/nuit et de la météo, calibrés sur *tes* données. À terme, un produit.

## État au 1er décembre 2026
- dbt-sqlite sur 470 activités, agrégats par activité (allure moyenne, D+). C'est du descriptif :
  une allure moyenne d'un ultra mélange montées, descentes, nuit et fatigue, donc elle ne permet
  d'apprendre aucun des effets visés. **La donnée utile est le stream seconde par seconde.**
- `trailpacer/` (ajouté) : GPX → grille 20 m → pente/courbure → score de technicité → modèle
  d'allure (Minetti + marche active VAM) → fatigue, nuit (hauteur du soleil), chaleur/froid.
  Tous les paramètres sont des a priori physiologiques **non validés** à ce stade.

## Phase 0 — Données (cette semaine)
1. `python extract_streams.py --min-km 15` : récupère les streams des sorties longues
   (SaintéLyon, Pyrénées-Méditerranée, Chartreuse, Verbier, longues sorties d'Issy).
2. Stocker en Parquet, lire avec DuckDB. dbt reste pertinent pour les marts d'activités
   (charge, progression), pas pour les 3 millions de points de streams.
3. Dans les marts, ajouter la météo déjà fournie par Strava (température, humidité, vent).

## Phase 1 — Backtest (le vrai travail de data science)
- Cible : erreur sur le temps de passage tous les 5 km.
- Validation **par course** (leave-one-race-out), jamais en tirant des points au hasard : des
  points voisins d'une même course sont quasi identiques et gonflent artificiellement le score.
- Baselines à battre : (a) allure moyenne constante, (b) Riegel, (c) GAP seul sans fatigue.
  Si le modèle ne les bat pas sur SaintéLyon quand il est ajusté sur les autres courses,
  il ne vaut rien, quelle que soit l'élégance du code.

## Phase 2 — Détection du type de sentier
- Un GPX ne contient aucune information de surface. Trois sources, par ordre de fiabilité :
  1. **OSM** (`surface`, `highway`, `sac_scale`, `mtb:scale`, `trail_visibility`) via Overpass :
     `terrain.fetch_osm_ways` / `assign_osm` sont écrits, non testés en ligne ici.
  2. **Géométrie** (rugosité du profil, sinuosité, raideur) : `terrain.gpx_features`.
  3. **Résidu de vitesse** sur les parcours que tu as déjà courus : vitesse observée / vitesse
     attendue par la pente. C'est le *label* qui manque : `model.calibrate_weights`, puis un
     gradient boosting quand il y aura assez de points.
- Évaluer en validation croisée par parcours, sinon le modèle apprend à reconnaître la course.

## Phase 3 — Début/fin de course, nuit, météo
- Fatigue : ne pas la confondre avec la nuit, qui arrive aussi tard dans la course. Il faut
  régresser conjointement temps écoulé, sun elevation, température, technicité (modèle mixte ou
  GBM avec effets partiels). Sinon la « pénalité nuit » est en réalité de la fatigue.
- Heat : 470 activités avec température Strava permettent d'estimer ta courbe personnelle.
- Prévision météo par point du parcours (Open-Meteo, par heure de passage) : brique à brancher.

## Phase 4 — Application
Streamlit en premier (upload GPX → profil, splits, nuit, courbe d'allure), puis FastAPI + MapLibre
si l'usage le justifie. Export CSV des temps de passage pour la montre.

## Phase 5 — Concurrencer Enduraw / UltraPacer
Les outils existants sont bien outillés (COROS « Pace Strategy » par segment avec météo,
UltraPlanRun avec calibrage depuis un fichier FIT, Enduraw avec analyse de course). L'espace libre
n'est pas « un plan personnalisé » mais : terrain réellement classifié (OSM + appris), nuit modélisée,
validation publique de la précision (backtests sur courses réelles). Ce qui manque pour un produit :
des données de plusieurs coureurs. À vérifier avant : les conditions de l'API Strava sur l'usage
des données d'autres utilisateurs et sur l'entraînement de modèles, et le RGPD.
