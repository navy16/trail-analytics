import os
import requests
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv

from refresh_token import renouveler_jetons

# Charger les variables d'environnement
load_dotenv(override=True)

STRAVA_API_URL = "https://www.strava.com/api/v3"
ACTIVITIES_ENDPOINT = f"{STRAVA_API_URL}/athlete/activities"

def fetch_activities(access_token, per_page=200, page=1):
    """Récupère les activités de Strava avec le jeton d'accès donné"""
    params = {
        "per_page": per_page,
        "page": page
    }
    headers = {"Authorization": f"Bearer {access_token}"}

    response = requests.get(ACTIVITIES_ENDPOINT, headers=headers, params=params)
    
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Erreur API Strava: {response.status_code}")
        print(response.text)
        return []

def parse_activities(activities):
    """Parse les activités Strava et crée un DataFrame"""
    activities_list = []
    
    for activity in activities:
        # Filtre : uniquement trail et running
        if activity['type'] not in ['Run', 'TrailRun']:
            continue
        
        activities_list.append({
            'activity_id': activity['id'],
            'name': activity['name'],
            'type': activity['type'],
            'distance_km': round(activity['distance'] / 1000, 2),
            'duration_seconds': activity['moving_time'],
            'elevation_gain_m': activity['total_elevation_gain'],
            'date': activity['start_date'][:10],
            'start_time': activity['start_date_local'],
            'average_speed_kmh': round((activity['distance'] / activity['moving_time'] * 3.6), 2) if activity['moving_time'] > 0 else 0,
            'max_speed_kmh': round(activity.get('max_speed', 0) * 3.6, 2),
            'kudos_count': activity.get('kudos_count', 0),
            'location_country': activity.get('location_country', 'Unknown'),
        })
    
    return pd.DataFrame(activities_list)

def main():
    print("🏃 Extraction des activités Strava...")

    # Renouvelle le jeton d'accès (valable 6 h) avant tout appel à l'API
    access_token = renouveler_jetons()["access_token"]

    # Récupère toutes les activités (pagination)
    all_activities = []
    page = 1

    while True:
        activities = fetch_activities(access_token, page=page)
        if not activities:
            break
        all_activities.extend(activities)
        print(f"  Page {page}: {len(activities)} activités récupérées")
        page += 1
    
    print(f"\n✅ Total: {len(all_activities)} activités")
    
    # Parse et crée DataFrame
    df = parse_activities(all_activities)
    
    if len(df) == 0:
        print("❌ Aucune activité trail/run trouvée")
        return
    
    print(f"📊 {len(df)} activités trail/run filtrées")
    
    # Sauvegarde en CSV
    output_path = os.path.join(os.path.dirname(__file__), 'dbt', 'seeds', 'strava_activities.csv')
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    df.to_csv(output_path, index=False)
    print(f"💾 Sauvegardé dans: {output_path}")
    
    # Affiche un aperçu
    print("\n📈 Aperçu des données:")
    print(df.head())
    print(f"\nStatistiques:")
    print(f"  Distance totale: {df['distance_km'].sum():.1f} km")
    print(f"  Vitesse moyenne: {df['average_speed_kmh'].mean():.2f} km/h")
    print(f"  Gain d'élévation: {df['elevation_gain_m'].sum():.0f} m")

if __name__ == "__main__":
    main()