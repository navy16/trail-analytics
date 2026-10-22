"""Constantes et repères de notation. Tout est modifiable ici."""

# Kilomètre-effort : distance_km + D+ / 100 (convention UTMB / trail).
KM_EFFORT_DPLUS_M = 100.0

# Repères (min -> 0 pts, max -> 100 pts) pour passer d'une valeur brute à un score 0-100.
# Pensés pour un traileur amateur -> confirmé ; à ajuster à ton niveau.
SCALES = {
    "vitesse": (9.0, 16.0),        # km/h, allure moyenne sur sorties rapides et plates
    "endurance": (30.0, 180.0),    # km-effort de la plus longue sortie
    "montee": (350.0, 900.0),      # m D+/h sur sorties vallonnées
    "descente": (18.0, 32.0),      # km/h, vitesse de pointe sur sorties vallonnées (proxy)
    "resistance": (0.60, 0.95),    # ratio vitesse-effort longue / moyenne
    "regularite": (0.20, 0.90),    # part de semaines avec >= 3 sorties (26 sem.)
    "volume": (20.0, 110.0),       # km-effort / semaine moyen (12 sem.)
}

LABELS = {
    "vitesse": "Vitesse",
    "endurance": "Endurance",
    "montee": "Montée",
    "descente": "Descente",
    "resistance": "Résistance",
    "regularite": "Régularité",
    "volume": "Volume",
}

# Charge d'entraînement (modèle de Banister / PMC)
CTL_DAYS = 42
ATL_DAYS = 7

# Noms génériques Strava : une sortie portant ce titre n'est pas une "course".
GENERIC_NAME = (
    r"^(morning|afternoon|evening|lunch|night)\s+(trail\s+)?run$"
    r"|^(course( à pied)?|trail|sortie)\s+(le matin|à midi|l.après-midi|en soirée|de nuit|le midi|dans l.après-midi)$"
)
