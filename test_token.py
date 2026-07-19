import os
import requests
from dotenv import load_dotenv

load_dotenv()

token = os.getenv('STRAVA_ACCESS_TOKEN')
headers = {"Authorization": f"Bearer {token}"}

url = "https://www.strava.com/api/v3/athlete"
response = requests.get(url, headers=headers)

print(f"Status: {response.status_code}")
print(f"Response: {response.json()}")