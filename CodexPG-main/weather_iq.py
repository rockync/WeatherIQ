#!/usr/bin/env python3

"""WeatherIQ web app: weather by ZIP or city and country."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlparse

from weather_by_zip import WEATHER_CODES, WEATHER_URL, get_json


ROOT = Path(__file__).resolve().parent
STATIC_ROOT = ROOT / "weather_iq_ui"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
POSTAL_LOOKUP_URL = "https://api.zippopotam.us/{country_code}/{postal_code}"
FIVE_DIGIT_POSTAL_COUNTRIES = (
    "US",
    "MX",
    "DE",
    "FR",
    "ES",
    "IT",
    "BR",
    "ZA",
    "MY",
    "TH",
    "TR",
    "PH",
    "PK",
    "BD",
    "LK",
)
SIX_DIGIT_POSTAL_COUNTRIES = (
    "IN",
    "SG",
    "RU",
    "KZ",
)

RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
STORM_CODES = {95, 96, 99}
FOG_CODES = {45, 48}
CLOUD_CODES = {2, 3}
HEAVY_CODES = {55, 57, 65, 67, 75, 82, 86, 96, 99}
MEDIUM_CODES = {53, 63, 73, 81, 95}


class MultiplePostalLocations(LookupError):
    def __init__(self, postal_code: str, choices: list[dict]) -> None:
        super().__init__(f"Multiple locations found for postal code {postal_code}.")
        self.postal_code = postal_code
        self.choices = choices


def weather_kind(weather_code: int) -> str:
    if weather_code in {0, 1}:
        return "clear"
    if weather_code == 2:
        return "partly-cloudy"
    if weather_code == 3:
        return "cloudy"
    if weather_code in FOG_CODES:
        return "fog"
    if weather_code in SNOW_CODES:
        return "snow"
    if weather_code in STORM_CODES:
        return "storm"
    if weather_code in RAIN_CODES:
        return "rain"
    return "unknown"


def weather_intensity(weather_code: int) -> str:
    if weather_code in HEAVY_CODES:
        return "heavy"
    if weather_code in MEDIUM_CODES:
        return "medium"
    return "light"


def climate_region(latitude: float) -> tuple[str, str]:
    absolute_latitude = abs(latitude)
    hemisphere = "Northern" if latitude >= 0 else "Southern"

    if absolute_latitude >= 66:
        return "polar", f"{hemisphere} polar"
    if absolute_latitude >= 48:
        return "cool-temperate", f"{hemisphere} cool temperate"
    if absolute_latitude <= 23.5:
        return "tropical", f"{hemisphere} tropical"
    return "temperate", f"{hemisphere} temperate"


def outfit_for_weather(
    weather_code: int,
    temperature_celsius: float,
    latitude: float,
) -> dict:
    kind = weather_kind(weather_code)
    region_key, region_name = climate_region(latitude)

    if kind == "storm":
        outfit = "storm-shell"
        headline = "Hooded storm shell with water-ready layers"
        items = ["sealed jacket", "waterproof boots", "compact umbrella"]
    elif kind == "rain":
        outfit = "raincoat"
        headline = "Raincoat, dry shoes, and a city umbrella"
        items = ["raincoat", "umbrella", "water-resistant shoes"]
    elif kind == "snow" or temperature_celsius <= 0:
        outfit = "parka"
        headline = "Insulated parka, warm boots, and cold-weather accessories"
        items = ["parka", "knit cap", "scarf", "winter boots"]
    elif temperature_celsius >= 30:
        outfit = "sunwear"
        headline = "Light breathable layers for hot weather"
        items = ["sun hat", "short sleeves", "light trousers"]
    elif kind == "fog" or temperature_celsius <= 11:
        outfit = "trench"
        headline = "Light coat with visibility-friendly contrast"
        items = ["long coat", "soft layers", "closed shoes"]
    elif region_key == "tropical":
        outfit = "tropical"
        headline = "Breathable warm-region outfit"
        items = ["linen shirt", "rolled cuffs", "light shoes"]
    else:
        outfit = "layered"
        headline = "Smart layered outfit for changing conditions"
        items = ["light jacket", "comfortable layers", "walking shoes"]

    return {
        "region_key": region_key,
        "region": region_name,
        "outfit": outfit,
        "headline": headline,
        "items": items,
    }


def fahrenheit_to_celsius(value: float) -> float:
    return (value - 32) * 5 / 9


def get_current_weather(latitude: float, longitude: float, fahrenheit: bool) -> dict:
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "wind_speed_10m,weather_code,is_day"
        ),
        "temperature_unit": "fahrenheit" if fahrenheit else "celsius",
        "wind_speed_unit": "mph" if fahrenheit else "kmh",
        "timezone": "auto",
    }
    return get_json(f"{WEATHER_URL}?{urlencode(params)}")


def lookup_city(city: str, country: str) -> dict:
    city = city.strip()
    country = country.strip()

    if not city:
        raise ValueError("City is required.")
    if not country:
        raise ValueError("Country is required.")

    params = {
        "name": city,
        "count": 12,
        "language": "en",
        "format": "json",
    }
    data = get_json(f"{GEOCODING_URL}?{urlencode(params)}")
    results = data.get("results", [])
    if not results:
        raise LookupError(f"No location found for {city}, {country}.")

    normalized_country = country.lower()
    for result in results:
        country_name = str(result.get("country", "")).lower()
        country_code = str(result.get("country_code", "")).lower()
        if normalized_country in {country_name, country_code}:
            return result

    for result in results:
        country_name = str(result.get("country", "")).lower()
        if normalized_country in country_name:
            return result

    raise LookupError(f"No location found for {city}, {country}.")


def postal_country_candidates(postal_code: str) -> tuple[str, ...]:
    if len(postal_code) == 6:
        return SIX_DIGIT_POSTAL_COUNTRIES
    return FIVE_DIGIT_POSTAL_COUNTRIES


def validate_postal_code(postal_code: str) -> str:
    postal_code = postal_code.strip()

    if not (postal_code.isdigit() and len(postal_code) in {5, 6}):
        raise ValueError("Postal code must be 5 or 6 digits.")

    return postal_code


def postal_location_from_place(data: dict, place: dict, country_code: str, index: int) -> dict:
    admin = place.get("state abbreviation") or place.get("state") or ""
    country = data.get("country") or country_code
    resolved_country_code = data.get("country abbreviation") or country_code

    return {
        "id": f"{resolved_country_code}:{index}",
        "mode": "zip",
        "query": data.get("post code") or "",
        "name": place["place name"],
        "admin": admin,
        "country": country,
        "country_code": resolved_country_code,
        "latitude": float(place["latitude"]),
        "longitude": float(place["longitude"]),
        "timezone": None,
    }


def lookup_postal_locations(postal_code: str) -> list[dict]:
    postal_code = validate_postal_code(postal_code)
    matches = []
    seen = set()

    for country_code in postal_country_candidates(postal_code):
        url = POSTAL_LOOKUP_URL.format(
            country_code=quote(country_code.lower()),
            postal_code=quote(postal_code),
        )
        try:
            data = get_json(url)
        except HTTPError as exc:
            if exc.code != HTTPStatus.NOT_FOUND:
                raise
            continue

        for index, place in enumerate(data.get("places", [])):
            location = postal_location_from_place(data, place, country_code, index)
            signature = (
                location["country_code"],
                location["name"],
                location["admin"],
                round(location["latitude"], 4),
                round(location["longitude"], 4),
            )
            if signature in seen:
                continue
            seen.add(signature)
            matches.append(location)

    return matches


def location_from_zip(postal_code: str, choice_id: str = "") -> dict:
    postal_code = validate_postal_code(postal_code)
    choices = lookup_postal_locations(postal_code)

    if not choices:
        raise LookupError(
            f"No location found for postal code {postal_code}. Try City search for more precision."
        )

    if choice_id:
        for choice in choices:
            if choice["id"] == choice_id:
                return choice
        raise ValueError("Select one of the listed postal-code locations.")

    if len(choices) > 1:
        raise MultiplePostalLocations(postal_code, choices)

    return choices[0]


def location_from_city(city: str, country: str) -> dict:
    result = lookup_city(city, country)
    admin = result.get("admin1") or result.get("admin2") or ""
    return {
        "mode": "city",
        "query": f"{city.strip()}, {country.strip()}",
        "name": result["name"],
        "admin": admin,
        "country": result["country"],
        "country_code": result["country_code"],
        "latitude": float(result["latitude"]),
        "longitude": float(result["longitude"]),
        "timezone": result.get("timezone"),
    }


def build_payload(params: dict[str, list[str]]) -> dict:
    mode = params.get("mode", ["zip"])[0]
    unit = params.get("unit", ["fahrenheit"])[0]
    fahrenheit = unit != "celsius"

    if mode == "zip":
        try:
            location = location_from_zip(
                params.get("zip", [""])[0],
                params.get("choice", [""])[0],
            )
        except MultiplePostalLocations as exc:
            return {
                "needs_selection": True,
                "postal_code": exc.postal_code,
                "choices": exc.choices,
            }
    elif mode == "city":
        location = location_from_city(
            params.get("city", [""])[0],
            params.get("country", [""])[0],
        )
    else:
        raise ValueError("Search mode must be ZIP or city.")

    weather = get_current_weather(
        location["latitude"],
        location["longitude"],
        fahrenheit=fahrenheit,
    )
    current = weather["current"]
    weather_code = int(current.get("weather_code", -1))
    temperature = float(current["temperature_2m"])
    apparent_temperature = float(current["apparent_temperature"])
    temperature_celsius = fahrenheit_to_celsius(temperature) if fahrenheit else temperature
    style = outfit_for_weather(weather_code, temperature_celsius, location["latitude"])
    is_day = int(current.get("is_day", 1)) == 1

    return {
        "location": location,
        "current": {
            "condition": WEATHER_CODES.get(weather_code, "Unknown"),
            "weather_code": weather_code,
            "temperature": temperature,
            "apparent_temperature": apparent_temperature,
            "humidity": current["relative_humidity_2m"],
            "wind_speed": current["wind_speed_10m"],
            "observed_at": current.get("time"),
            "is_day": is_day,
        },
        "units": {
            "temperature": "F" if fahrenheit else "C",
            "wind_speed": "mph" if fahrenheit else "km/h",
        },
        "visual": {
            "kind": weather_kind(weather_code),
            "intensity": weather_intensity(weather_code),
            "sky": "day" if is_day else "night",
        },
        "style": style,
        "timezone": weather.get("timezone") or location.get("timezone"),
    }


class WeatherIQHandler(BaseHTTPRequestHandler):
    server_version = "WeatherIQ/1.0"

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/weatheriq":
            self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
            self.end_headers()
            return
        self.handle_static(parsed.path, head_only=True)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/weatheriq":
            self.handle_weather_api(parsed.query)
            return
        self.handle_static(parsed.path)

    def handle_weather_api(self, query: str) -> None:
        try:
            payload = build_payload(parse_qs(query))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except LookupError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
        except HTTPError as exc:
            if exc.code == HTTPStatus.NOT_FOUND:
                self.send_json({"error": "Location was not found."}, HTTPStatus.NOT_FOUND)
            else:
                self.send_json({"error": f"Weather service error: {exc}"}, HTTPStatus.BAD_GATEWAY)
        except URLError as exc:
            self.send_json({"error": f"Network error: {exc.reason}"}, HTTPStatus.BAD_GATEWAY)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            self.send_json(
                {"error": f"Unexpected weather service response: {exc}"},
                HTTPStatus.BAD_GATEWAY,
            )
        else:
            self.send_json(payload)

    def handle_static(self, request_path: str, head_only: bool = False) -> None:
        relative_path = request_path.lstrip("/") or "index.html"
        candidate = (STATIC_ROOT / relative_path).resolve()

        try:
            candidate.relative_to(STATIC_ROOT.resolve())
        except ValueError:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        if candidate.is_dir():
            candidate = candidate / "index.html"

        if not candidate.exists():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        content = candidate.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        if not head_only:
            self.wfile.write(content)

    def send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        content = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the WeatherIQ web app.")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind.")
    parser.add_argument("--port", type=int, default=8001, help="Port to listen on.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), WeatherIQHandler)
    print(f"WeatherIQ running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping WeatherIQ.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
