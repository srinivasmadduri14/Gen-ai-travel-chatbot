import logging
import json
import os
import time
from typing import Dict, List, Optional, Tuple

import requests

try:
    import redis
except ImportError:
    redis = None


logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
REQUEST_HEADERS = {
    "User-Agent": "TravelAI/1.0 (hotel-search)",
    "Accept": "application/json",
}

GEOCODE_CACHE_TTL = 60 * 60 * 6
HOTELS_CACHE_TTL = 60 * 15
_geocode_cache: Dict[str, Dict] = {}
_hotels_cache: Dict[str, Dict] = {}


def _build_redis_client():
    redis_url = (os.getenv("REDIS_URL") or "").strip()
    if not redis_url or redis is None:
        return None
    try:
        client = redis.Redis.from_url(redis_url, socket_timeout=2, socket_connect_timeout=2, decode_responses=True)
        client.ping()
        return client
    except Exception as redis_error:
        logger.warning("Redis unavailable for hotel cache: %s", redis_error)
        return None


_redis_client = _build_redis_client()


def _cache_backend_name() -> str:
    return "redis" if _redis_client is not None else "memory"


def _cache_namespace(cache: Dict[str, Dict]) -> str:
    if cache is _geocode_cache:
        return "hotel_search:geocode"
    return "hotel_search:results"


def _redis_key(cache: Dict[str, Dict], key: str) -> str:
    return f"{_cache_namespace(cache)}:{key}"


def _normalize_text(value: Optional[str]) -> str:
    return (value or "").strip()


def _cache_get(cache: Dict[str, Dict], key: str) -> Optional[Dict]:
    if _redis_client is not None:
        try:
            raw = _redis_client.get(_redis_key(cache, key))
            if raw:
                return json.loads(raw)
        except Exception as redis_error:
            logger.debug("Redis cache read failed for key '%s': %s", key, redis_error)

    entry = cache.get(key)
    if not entry:
        return None
    if time.time() > entry.get("expires_at", 0):
        cache.pop(key, None)
        return None
    return entry.get("value")


def _cache_set(cache: Dict[str, Dict], key: str, value: Dict, ttl_seconds: int) -> None:
    if _redis_client is not None:
        try:
            _redis_client.setex(_redis_key(cache, key), ttl_seconds, json.dumps(value))
            return
        except Exception as redis_error:
            logger.debug("Redis cache write failed for key '%s': %s", key, redis_error)

    cache[key] = {
        "value": value,
        "expires_at": time.time() + ttl_seconds,
    }


def _budget_price_range(budget: Optional[str]) -> Tuple[int, int]:
    budget_key = _normalize_text(budget).lower()
    ranges = {
        "budget": (1800, 4200),
        "mid": (4500, 8000),
        "medium": (4500, 8000),
        "luxury": (9000, 22000),
    }
    return ranges.get(budget_key, (3000, 11000))


def _radius_from_place(geocode_result: Dict) -> int:
    place_type = _normalize_text(geocode_result.get("type")).lower()
    if place_type in {"city", "administrative"}:
        return 9000
    if place_type in {"town", "suburb", "borough"}:
        return 6000
    if place_type in {"village", "hamlet", "neighbourhood"}:
        return 3500
    return 7000


def _geocode_city(city: str) -> Optional[Dict]:
    cache_key = city.lower()
    cached = _cache_get(_geocode_cache, cache_key)
    if cached:
        return cached

    try:
        response = requests.get(
            NOMINATIM_URL,
            params={
                "q": city,
                "format": "jsonv2",
                "limit": 1,
                "addressdetails": 1,
            },
            headers=REQUEST_HEADERS,
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list) or not payload:
            return None
        result = payload[0]
        _cache_set(_geocode_cache, cache_key, result, GEOCODE_CACHE_TTL)
        return result
    except requests.RequestException as request_error:
        logger.warning("City geocoding failed for '%s': %s", city, request_error)
        return None
    except (TypeError, ValueError) as parse_error:
        logger.warning("City geocode parse error for '%s': %s", city, parse_error)
        return None


def _query_hotels(lat: float, lon: float, radius: int) -> Tuple[List[Dict], Optional[str]]:
    query = f"""
    [out:json][timeout:20];
    (
      node["tourism"~"hotel|guest_house|hostel|motel"](around:{radius},{lat},{lon});
      way["tourism"~"hotel|guest_house|hostel|motel"](around:{radius},{lat},{lon});
      relation["tourism"~"hotel|guest_house|hostel|motel"](around:{radius},{lat},{lon});
    );
    out center 80;
    """.strip()

    for endpoint in OVERPASS_ENDPOINTS:
        try:
            response = requests.post(
                endpoint,
                data=query,
                headers=REQUEST_HEADERS,
                timeout=18,
            )
            response.raise_for_status()
            payload = response.json()
            elements = payload.get("elements", [])
            if isinstance(elements, list):
                return elements, endpoint
        except requests.RequestException as request_error:
            logger.warning("Overpass query failed on %s: %s", endpoint, request_error)
        except (TypeError, ValueError) as parse_error:
            logger.warning("Overpass parse error on %s: %s", endpoint, parse_error)

    return [], None


def _price_from_name(name: str, min_price: int, max_price: int) -> int:
    price_span = max_price - min_price
    return min_price + (abs(hash(name)) % (price_span + 1))


def _rating_from_name(name: str) -> float:
    return round(3.8 + ((abs(hash(f"rating:{name}")) % 13) / 10), 1)


def _location_from_tags(tags: Dict, fallback_city: str) -> str:
    location_parts = [
        tags.get("addr:suburb"),
        tags.get("addr:city"),
        tags.get("addr:state"),
    ]
    location_text = ", ".join([part for part in location_parts if part])
    return location_text or fallback_city


def _coordinates_from_element(element: Dict) -> Optional[Dict]:
    lat = element.get("lat")
    lon = element.get("lon")

    if lat is None or lon is None:
        center = element.get("center") or {}
        lat = center.get("lat")
        lon = center.get("lon")

    if lat is None or lon is None:
        return None

    return {
        "lat": round(float(lat), 6),
        "lon": round(float(lon), 6),
    }


def search_hotels_with_meta(city, budget=None, style=None):
    city_text = _normalize_text(city)
    if len(city_text) < 2 or len(city_text) > 120:
        return [], {
            "ok": False,
            "message": "Please enter a valid city name.",
            "source": "validation",
            "from_cache": False,
            "cache_backend": _cache_backend_name(),
        }

    cache_key = f"{city_text.lower()}|{_normalize_text(budget).lower()}|{_normalize_text(style).lower()}"
    cached = _cache_get(_hotels_cache, cache_key)
    if cached:
        return cached["hotels"], {
            "ok": True,
            "message": "Showing cached hotel results.",
            "source": cached.get("source", "cache"),
            "from_cache": True,
            "cache_backend": _cache_backend_name(),
        }

    geocode_result = _geocode_city(city_text)
    if not geocode_result:
        return [], {
            "ok": False,
            "message": "City not found. Try a nearby city or correct spelling.",
            "source": "geocoder",
            "from_cache": False,
            "cache_backend": _cache_backend_name(),
        }

    try:
        lat = float(geocode_result.get("lat"))
        lon = float(geocode_result.get("lon"))
    except (TypeError, ValueError):
        return [], {
            "ok": False,
            "message": "Location data is unavailable for this city.",
            "source": "geocoder",
            "from_cache": False,
            "cache_backend": _cache_backend_name(),
        }

    radius = _radius_from_place(geocode_result)
    place_label = geocode_result.get("display_name", city_text).split(",")[0].strip() or city_text
    min_price, max_price = _budget_price_range(budget)
    style_label = _normalize_text(style).lower()

    raw_hotels, source_endpoint = _query_hotels(lat, lon, radius)
    if not raw_hotels:
        return [], {
            "ok": False,
            "message": "Hotel search service is temporarily busy. Please try again in a moment.",
            "source": "overpass",
            "from_cache": False,
            "cache_backend": _cache_backend_name(),
        }

    hotels = []
    seen = set()

    for element in raw_hotels:
        tags = element.get("tags") or {}
        name = _normalize_text(tags.get("name"))
        if not name:
            continue

        coordinates = _coordinates_from_element(element)
        coord_key = ""
        if coordinates:
            coord_key = f"{coordinates['lat']}:{coordinates['lon']}"

        dedupe_key = f"{name.lower()}|{coord_key}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        location_text = _location_from_tags(tags, place_label)
        hotels.append({
            "name": name,
            "city": city_text,
            "location": location_text,
            "coordinates": coordinates,
            "price": _price_from_name(f"{name}:{city_text}:{style_label}", min_price, max_price),
            "price_source": "estimated",
            "rating": _rating_from_name(f"{name}:{city_text}"),
            "rating_source": "estimated",
            "image": f"https://source.unsplash.com/1600x900/?hotel,{city_text},{name}",
            "data_source": "OpenStreetMap",
        })

        if len(hotels) >= 12:
            break

    if not hotels:
        return [], {
            "ok": False,
            "message": "No hotels found in this area. Try a nearby city.",
            "source": "overpass",
            "from_cache": False,
            "cache_backend": _cache_backend_name(),
        }

    _cache_set(
        _hotels_cache,
        cache_key,
        {"hotels": hotels, "source": source_endpoint or "overpass"},
        HOTELS_CACHE_TTL,
    )

    return hotels, {
        "ok": True,
        "message": "Results fetched successfully.",
        "source": source_endpoint or "overpass",
        "from_cache": False,
        "cache_backend": _cache_backend_name(),
    }


def search_hotels(city, budget=None, style=None):
    hotels, _ = search_hotels_with_meta(city, budget=budget, style=style)
    return hotels