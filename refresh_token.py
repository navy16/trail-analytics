import os
import requests
from dotenv import load_dotenv, set_key

load_dotenv(override=True)

reponse = requests.post(
    "https://www.strava.com/oauth/token",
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

set_key(".env", "STRAVA_ACCESS_TOKEN", jetons["access_token"])
set_key(".env", "STRAVA_REFRESH_TOKEN", jetons["refresh_token"])
print("Jetons renouvelés. Expiration dans", jetons["expires_in"], "secondes.")