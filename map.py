import requests
import os
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

ORS_API_KEY = os.getenv("ORS_API_KEY")

def get_distance_eta(origin, destination):
    if not ORS_API_KEY:
        return None, None

    origin_coords = get_coords(origin)
    destination_coords = get_coords(destination)

    if not origin_coords or not destination_coords:
        return None, None

    url = "https://api.openrouteservice.org/v2/directions/driving-car"

    headers = {
        "Authorization": ORS_API_KEY,
        "Content-Type": "application/json"
    }

    body = {
        "coordinates": [
            origin_coords,
            destination_coords
        ]
    }

    try:
        response = requests.post(url, json=body, headers=headers, timeout=15)
        response.raise_for_status()
        res = response.json()

        if "routes" not in res or not res["routes"]:
            logger.warning("Map service returned no routes for %s -> %s", origin, destination)
            return None, None

        distance = res["routes"][0]["summary"]["distance"] / 1000
        duration = res["routes"][0]["summary"]["duration"] / 3600

        return round(distance, 2), round(duration, 2)

    except requests.exceptions.RequestException as request_error:
        logger.exception("Map distance request failed for %s -> %s: %s", origin, destination, request_error)
        return None, None
    except (KeyError, IndexError, TypeError, ValueError) as parse_error:
        logger.exception("Map distance parsing failed for %s -> %s: %s", origin, destination, parse_error)
        return None, None


def get_coords(place):
    if not ORS_API_KEY:
        return None

    geo_url = f"https://api.openrouteservice.org/geocode/search?api_key={ORS_API_KEY}&text={place}"

    try:
        response = requests.get(geo_url, timeout=10)
        response.raise_for_status()
        res = response.json()
        features = res.get("features") or []
        if not features:
            logger.warning("Map geocoding returned no features for place=%s", place)
            return None
        return features[0]["geometry"]["coordinates"]
    except requests.exceptions.RequestException as request_error:
        logger.exception("Map geocoding request failed for place=%s: %s", place, request_error)
        return None
    except (KeyError, IndexError, TypeError, ValueError) as parse_error:
        logger.exception("Map geocoding parsing failed for place=%s: %s", place, parse_error)
        return None