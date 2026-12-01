import os
import requests
from dotenv import load_dotenv, set_key

STRAVA_OAUTH_URL = "https://www.strava.com/oauth/token"


def renouveler_jetons(chemin_env=".env"):
    """Renouvelle le jeton d'accès Strava avec STRAVA_REFRESH_TOKEN.

    Réécrit les deux jetons dans le fichier .env et renvoie la réponse de Strava
    (dict avec access_token, refresh_token, expires_in).
    """
    load_dotenv(chemin_env, override=True)  # le .env prime toujours sur l'environnement système

    reponse = requests.post(
        STRAVA_OAUTH_URL,
        data={
            "client_id": os.getenv("STRAVA_CLIENT_ID"),
            "client_secret": os.getenv("STRAVA_CLIENT_SECRET"),
            "grant_type": "refresh_token",
            "refresh_token": os.getenv("STRAVA_REFRESH_TOKEN"),
        },
        timeout=30,
    )
    reponse.raise_for_status()
    jetons = reponse.json()

    set_key(chemin_env, "STRAVA_ACCESS_TOKEN", jetons["access_token"])
    set_key(chemin_env, "STRAVA_REFRESH_TOKEN", jetons["refresh_token"])
    return jetons


if __name__ == "__main__":
    jetons = renouveler_jetons()
    print("Jetons renouvelés. Expiration dans", jetons["expires_in"], "secondes.")
