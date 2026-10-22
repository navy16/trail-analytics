# Import RunMotion Coach

Dépose ici tes exports RunMotion Coach, puis `python -m trailboard build` :

- **CSV** (séparateur `,` ou `;`) — colonnes reconnues (FR/EN) : `date`, `titre/nom`, `distance` (km), `durée` (`hh:mm:ss` ou secondes), `D+`, `fc moyenne` (optionnel).
- **GPX / TCX** — distance, durée et D+ sont recalculés depuis la trace.

Les doublons avec Strava (même jour, distance à ±5 %) sont ignorés : Strava reste prioritaire.
