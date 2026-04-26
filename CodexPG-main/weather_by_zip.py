#!/usr/bin/env python3

"""Fetch current weather for a US ZIP code.

This script uses the free Zippopotam.us API to map a ZIP code to latitude and
longitude, then queries the Open-Meteo API for current weather data.
"""

from __future__ import annotations

import argparse
import json
import ssl
import sys
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


ZIP_LOOKUP_URL = "https://api.zippopotam.us/us/{zip_code}"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


@lru_cache(maxsize=1)
def ssl_context() -> ssl.SSLContext:
    verify_paths = ssl.get_default_verify_paths()
    candidates = (
        verify_paths.cafile,
        verify_paths.openssl_cafile,
        "/etc/ssl/cert.pem",
    )

    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return ssl.create_default_context(cafile=str(candidate))

    return ssl.create_default_context()


def get_json(url: str) -> dict:
    with urlopen(url, timeout=10, context=ssl_context()) as response:
        return json.load(response)


def lookup_zip(zip_code: str) -> tuple[str, str, float, float]:
    data = get_json(ZIP_LOOKUP_URL.format(zip_code=zip_code))
    place = data["places"][0]
    city = place["place name"]
    state = place["state abbreviation"]
    latitude = float(place["latitude"])
    longitude = float(place["longitude"])
    return city, state, latitude, longitude


def get_weather(latitude: float, longitude: float, fahrenheit: bool) -> dict:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
        "temperature_unit": "fahrenheit" if fahrenheit else "celsius",
        "wind_speed_unit": "mph" if fahrenheit else "kmh",
    }
    return get_json(f"{WEATHER_URL}?{urlencode(params)}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Get current weather for a US ZIP code."
    )
    parser.add_argument("zip_code", help="5-digit US ZIP code")
    parser.add_argument(
        "--celsius",
        action="store_true",
        help="Display temperature in Celsius instead of Fahrenheit",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    zip_code = args.zip_code.strip()

    if not (zip_code.isdigit() and len(zip_code) == 5):
        print("Error: ZIP code must be exactly 5 digits.", file=sys.stderr)
        return 1

    try:
        city, state, latitude, longitude = lookup_zip(zip_code)
        weather = get_weather(latitude, longitude, fahrenheit=not args.celsius)
    except HTTPError as exc:
        if exc.code == 404:
            print(f"Error: ZIP code {zip_code} was not found.", file=sys.stderr)
            return 1
        print(f"HTTP error: {exc}", file=sys.stderr)
        return 1
    except URLError as exc:
        print(f"Network error: {exc.reason}", file=sys.stderr)
        return 1
    except (KeyError, IndexError, ValueError, json.JSONDecodeError) as exc:
        print(f"Unexpected API response: {exc}", file=sys.stderr)
        return 1

    current = weather["current"]
    temp_unit = "F" if not args.celsius else "C"
    wind_unit = "mph" if not args.celsius else "km/h"
    condition = WEATHER_CODES.get(current.get("weather_code"), "Unknown")

    print(f"Weather for {city}, {state} ({zip_code})")
    print(f"Condition: {condition}")
    print(f"Temperature: {current['temperature_2m']} {temp_unit}")
    print(f"Feels like: {current['apparent_temperature']} {temp_unit}")
    print(f"Humidity: {current['relative_humidity_2m']}%")
    print(f"Wind speed: {current['wind_speed_10m']} {wind_unit}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
