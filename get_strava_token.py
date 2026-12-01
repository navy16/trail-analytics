import os
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

CLIENT_ID = os.getenv("STRAVA_CLIENT_ID")
CLIENT_SECRET = os.getenv("STRAVA_CLIENT_SECRET")
CODE = os.getenv("STRAVA_CODE")

url = "https://www.strava.com/oauth/token"
payload = {
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "code": CODE,
    "grant_type": "authorization_code"
}

response = requests.post(url, data=payload)
token_data = response.json()

print("✅ Nouveau token:")
print(f"Access Token: {token_data.get('access_token')}")
print(f"Refresh Token: {token_data.get('refresh_token')}")

# Copie le nouveau access token dans ton .env