"""Modèle d'allure personnel : coût énergétique (Minetti) + correctifs appris sur tes données."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


def minetti_cost(i):
    """Coût de la course (J/kg/m) en fonction de la pente `i` (fraction), Minetti 2002."""
    i = np.clip(i, -0.45, 0.45)
    return 155.4 * i**5 - 30.4 * i**4 - 43.3 * i**3 + 46.3 * i**2 + 19.5 * i + 3.6


def grade_factor(i):
    """Vitesse relative à la vitesse à plat (=1) à effort métabolique constant."""
    return minetti_cost(0.0) / np.maximum(minetti_cost(i), 0.8)


@dataclass
class PersonalModel:
    flat_speed: float = 3.0          # m/s sur du plat roulant, frais (3.0 m/s = 5'33"/km)
    vam: float = 800.0               # plafond de vitesse verticale en montée raide (m/h)
    tech_penalty: float = 0.35       # ralentissement max sur terrain très technique (score=1)
    descent_cap: float = 4.5         # m/s max en descente
    fatigue_per_h: float = 0.012     # perte de vitesse par heure (après 2 h), fraction
    night_penalty: float = 0.06      # ralentissement de nuit à score technique = 0
    night_tech_extra: float = 0.12   # ralentissement de nuit additionnel à score technique = 1
    heat_opt_c: float = 12.0
    heat_per_c: float = 0.006        # ralentissement par °C au-dessus de heat_opt_c
    cold_per_c: float = 0.002        # ralentissement par °C en dessous de 0 °C
    meta: dict = field(default_factory=dict)

    def base_speed(self, grade: np.ndarray, tech: np.ndarray) -> np.ndarray:
        """Vitesse frais/jour/température neutre (m/s) selon pente et technicité."""
        run = self.flat_speed * grade_factor(grade)
        run = np.minimum(run, self.descent_cap)
        # en montée raide, la vitesse verticale est plafonnée par la VAM (m/h) : v * g <= VAM/3600
        cap = np.where(grade > 0.05, self.vam / 3600.0 / np.maximum(grade, 1e-3), np.inf)
        v = np.minimum(run, cap)
        # la technicité pèse plus en descente (freinage, appuis) qu'en montée
        weight = np.where(grade < -0.04, 1.3, np.where(grade > 0.08, 0.7, 1.0))
        return v * (1 - self.tech_penalty * np.clip(tech * weight, 0, 1))

    def fatigue_mult(self, elapsed_s: float) -> float:
        h = max(0.0, elapsed_s / 3600.0 - 2.0)
        return 1.0 / (1.0 + self.fatigue_per_h * h * (1 + 0.04 * h))  # légèrement convexe

    def night_mult(self, is_night: bool, tech: float) -> float:
        if not is_night:
            return 1.0
        return 1.0 / (1.0 + self.night_penalty + self.night_tech_extra * tech)

    def weather_mult(self, temp_c: float | None) -> float:
        if temp_c is None:
            return 1.0
        if temp_c > self.heat_opt_c:
            return 1.0 / (1.0 + self.heat_per_c * (temp_c - self.heat_opt_c))
        if temp_c < 0:
            return 1.0 / (1.0 + self.cold_per_c * (0 - temp_c))
        return 1.0


# --- Calibrage sur streams Strava ------------------------------------------------------

def fit_from_streams(streams: list[pd.DataFrame], base: PersonalModel | None = None) -> PersonalModel:
    """Ajuste flat_speed, vam et fatigue_per_h depuis des streams.

    Chaque DataFrame : colonnes time (s), distance (m), altitude (m), velocity_smooth (m/s),
    grade_smooth (%). Les effectifs sont petits : on ajuste peu de paramètres, avec valeurs
    par défaut physiologiques comme prior.
    """
    m = base or PersonalModel()
    frames = []
    for s in streams:
        s = s.copy()
        s["grade"] = s["grade_smooth"] / 100.0
        s = s[(s.velocity_smooth > 0.3)]  # on retire les arrêts
        frames.append(s)
    d = pd.concat(frames, ignore_index=True)

    flat = d[(d.grade.abs() < 0.02) & (d.time < 2 * 3600)]
    if len(flat) > 300:
        m.flat_speed = float(flat.velocity_smooth.median())

    steep = d[(d.grade > 0.15) & (d.time < 4 * 3600)]
    if len(steep) > 200:
        vam = (steep.velocity_smooth * steep.grade * 3600.0).median()
        m.vam = float(np.clip(vam, 300, 1100))

    # fatigue : écart entre vitesse observée et vitesse attendue (modèle courant), par heure
    exp = m.base_speed(d.grade.values, np.zeros(len(d)))
    ratio = (d.velocity_smooth.values / exp)
    hrs = d.time.values / 3600.0
    mask = (hrs > 2) & np.isfinite(ratio) & (ratio > 0.3) & (ratio < 2.0)
    if mask.sum() > 500:
        # pente de ratio ~ 1 - k*(h-2) → k
        k = -np.polyfit(hrs[mask] - 2.0, ratio[mask], 1)[0] / max(np.median(ratio[mask]), 1e-6)
        m.fatigue_per_h = float(np.clip(k, 0.0, 0.05))
    m.meta["n_points"] = int(len(d))
    return m


def calibrate_weights(features: pd.DataFrame, residual: pd.Series) -> dict:
    """Régression des résidus de vitesse (observé/attendu) sur les features de technicité.

    À lancer sur le(s) parcours que tu as DÉJÀ courus (streams Strava + features GPX) :
    le résidu est le label qui manque pour passer du score heuristique à un score appris.
    Renvoie les coefficients ; remplace par un GradientBoosting dès que n > ~50 000 points.
    """
    X = features[["steep", "sinuo", "rough"]].values
    X = (X - X.mean(0)) / (X.std(0) + 1e-9)
    y = np.log(residual.clip(0.2, 2.0).values)
    A = np.c_[X, np.ones(len(X))]
    coef, *_ = np.linalg.lstsq(A, y, rcond=None)
    return {"steep": coef[0], "sinuo": coef[1], "rough": coef[2], "intercept": coef[3]}
