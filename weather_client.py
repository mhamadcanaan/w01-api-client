"""Client for the OpenWeatherMap current-weather API.

get_current_weather(city) returns {"city", "temp_c", "description"} or raises
one of the WeatherError subclasses below, so callers never see raw
requests/JSON exceptions.
"""

import os

import requests
from dotenv import load_dotenv

API_URL = "https://api.openweathermap.org/data/2.5/weather"
TIMEOUT_SECONDS = 10
API_KEY_ENV = "OPENWEATHER_API_KEY"


class WeatherError(Exception):
    """Base class for every error this module raises."""


class MissingApiKey(WeatherError):
    """OPENWEATHER_API_KEY is not set."""


class CityNotFound(WeatherError):
    """The API returned 404: no city with that name."""


class AuthError(WeatherError):
    """The API returned 401: the key is wrong or not active yet."""


class ApiUnavailable(WeatherError):
    """Timeout, connection failure or a 5xx server error."""


class InvalidResponse(WeatherError):
    """The body was not JSON, lacked expected fields, or had an unexpected status."""


def get_api_key():
    """Load .env and return the API key, or raise MissingApiKey."""
    load_dotenv()
    key = os.getenv(API_KEY_ENV, "").strip()
    if not key:
        raise MissingApiKey(
            f"{API_KEY_ENV} is not set. Copy .env.example to .env and add your key."
        )
    return key


def get_current_weather(city, session=None):
    """Return the current weather for `city` as a dict.

    `session` lets tests pass a mock instead of making real HTTP calls.
    """
    api_key = get_api_key()
    http = session or requests
    params = {"q": city, "appid": api_key, "units": "metric"}

    try:
        response = http.get(API_URL, params=params, timeout=TIMEOUT_SECONDS)
    except requests.exceptions.Timeout as exc:
        raise ApiUnavailable(f"Request timed out after {TIMEOUT_SECONDS}s") from exc
    except requests.exceptions.RequestException as exc:
        raise ApiUnavailable(f"Could not reach the weather service: {exc}") from exc

    status = response.status_code
    if status == 401:
        raise AuthError("API key was rejected (401)")
    if status == 404:
        raise CityNotFound(f"City not found: {city}")
    if status >= 500:
        raise ApiUnavailable(f"Weather service error ({status})")
    if not 200 <= status < 300:
        raise InvalidResponse(f"Unexpected HTTP status {status}")

    try:
        data = response.json()
    except ValueError as exc:  # includes json.JSONDecodeError
        raise InvalidResponse("Response was not valid JSON") from exc

    try:
        return {
            "city": data["name"],
            "temp_c": data["main"]["temp"],
            "description": data["weather"][0]["description"],
        }
    except (KeyError, IndexError, TypeError) as exc:
        raise InvalidResponse(f"Response is missing expected field: {exc}") from exc
