"""Tests du renouvellement automatique du jeton Strava dans extract_strava.py.

Placé dans tests/ avec les autres tests de scripts racine ; aucun appel réseau,
le .env est un fichier temporaire.
"""
import os

import extract_strava
import refresh_token


class FausseReponse:
    def __init__(self, donnees, status_code=200):
        self._donnees = donnees
        self.status_code = status_code
        self.text = ""

    def raise_for_status(self):
        pass

    def json(self):
        return self._donnees


def test_renouveler_jetons_ecrit_le_env_temporaire(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("STRAVA_CLIENT_ID=1\nSTRAVA_CLIENT_SECRET=s\nSTRAVA_REFRESH_TOKEN=ancien_refresh\n")
    appels = []

    def faux_post(url, data=None, timeout=None):
        appels.append((url, data))
        return FausseReponse({"access_token": "nouveau_acces", "refresh_token": "nouveau_refresh", "expires_in": 21600})

    monkeypatch.setattr(refresh_token.requests, "post", faux_post)
    jetons = refresh_token.renouveler_jetons(str(env))

    assert jetons["access_token"] == "nouveau_acces"
    assert appels[0][1]["grant_type"] == "refresh_token"
    assert appels[0][1]["refresh_token"] == "ancien_refresh"
    contenu = env.read_text()
    assert "nouveau_acces" in contenu and "nouveau_refresh" in contenu


def test_main_utilise_le_nouveau_jeton(tmp_path, monkeypatch):
    # Évite que le test pollue l'environnement ou le CSV réel
    monkeypatch.setattr(extract_strava, "__file__", str(tmp_path / "extract_strava.py"))
    jetons_vus = []

    def faux_renouveler():
        return {"access_token": "jeton_frais", "refresh_token": "r", "expires_in": 1}

    activite = {
        "id": 1, "name": "Sortie", "type": "Run", "distance": 10000, "moving_time": 3000,
        "total_elevation_gain": 100, "start_date": "2026-01-01T08:00:00Z",
        "start_date_local": "2026-01-01T09:00:00Z",
    }

    def faux_get(url, headers=None, params=None):
        jetons_vus.append(headers["Authorization"])
        return FausseReponse([activite] if params["page"] == 1 else [])

    monkeypatch.setattr(extract_strava, "renouveler_jetons", faux_renouveler)
    monkeypatch.setattr(extract_strava.requests, "get", faux_get)
    extract_strava.main()

    assert jetons_vus and all(h == "Bearer jeton_frais" for h in jetons_vus)
    assert os.path.exists(tmp_path / "dbt" / "seeds" / "strava_activities.csv")
