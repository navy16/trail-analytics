# Hypothèses du modèle

## Charge d'entraînement (mart_fitness_load)
- Charge journalière = km-effort = distance_km + D+ / 100.
- Moyenne mobile exponentielle, formule exacte : α = 1 − e^(−1/τ).
- CTL (forme) : τ = 42 jours, α = 0,023525.
- ATL (fatigue) : τ = 7 jours, α = 0,133122.
- TSB = CTL − ATL, calculé le jour même (pas la veille).
- Niveau de départ : CTL = ATL = 0 au premier jour de l'historique.
- Période de chauffe : les ~126 premiers jours (3 × τ_CTL) sont à ignorer dans les analyses.
- Les seuils de TSB d'autres outils ne sont pas transférables : l'unité n'est pas la même (km-effort).