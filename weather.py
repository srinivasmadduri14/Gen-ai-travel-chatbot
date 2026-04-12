import requests
import os
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

def get_weather(city):
    api_key = os.getenv("OPENWEATHER_API_KEY")

    if not api_key:
        return "Weather service not configured"

    url = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        if "main" not in data or "weather" not in data:
            logger.warning("Weather payload missing expected keys for city=%s", city)
            return "Weather not available"

        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]

        return f"{temp}°C, {desc}"

    except requests.exceptions.RequestException as request_error:
        logger.exception("Weather service request failed for city=%s: %s", city, request_error)
        return "Weather not available"
    except (KeyError, IndexError, TypeError, ValueError) as parse_error:
        logger.exception("Weather response parsing failed for city=%s: %s", city, parse_error)
        return "Weather not available"