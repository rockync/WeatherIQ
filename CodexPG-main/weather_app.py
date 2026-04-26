#!/usr/bin/env python3

"""Local web app for weather_by_zip.py."""

from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from weather_by_zip import WEATHER_CODES, get_weather, lookup_zip


ROOT = Path(__file__).resolve().parent
STATIC_ROOT = ROOT / "weather_ui"


def weather_kind(weather_code: int) -> str:
    if weather_code in {0, 1}:
        return "clear"
    if weather_code == 2:
        return "partly-cloudy"
    if weather_code == 3:
        return "cloudy"
    if weather_code in {45, 48}:
        return "fog"
    if weather_code in {71, 73, 75, 77, 85, 86}:
        return "snow"
    if weather_code in {95, 96, 99}:
        return "storm"
    if weather_code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        return "rain"
    return "unknown"


def weather_intensity(weather_code: int) -> str:
    if weather_code in {55, 57, 65, 67, 75, 82, 86, 96, 99}:
        return "heavy"
    if weather_code in {53, 63, 73, 81, 95}:
        return "medium"
    return "light"


def build_payload(zip_code: str, celsius: bool) -> dict:
    zip_code = zip_code.strip()
    if not (zip_code.isdigit() and len(zip_code) == 5):
        raise ValueError("ZIP code must be exactly 5 digits.")

    city, state, latitude, longitude = lookup_zip(zip_code)
    weather = get_weather(latitude, longitude, fahrenheit=not celsius)
    current = weather["current"]
    weather_code = int(current.get("weather_code", -1))

    return {
        "location": {
            "zip": zip_code,
            "city": city,
            "state": state,
            "latitude": latitude,
            "longitude": longitude,
        },
        "current": {
            "condition": WEATHER_CODES.get(weather_code, "Unknown"),
            "weather_code": weather_code,
            "temperature": current["temperature_2m"],
            "apparent_temperature": current["apparent_temperature"],
            "humidity": current["relative_humidity_2m"],
            "wind_speed": current["wind_speed_10m"],
            "observed_at": current.get("time"),
        },
        "units": {
            "temperature": "C" if celsius else "F",
            "wind_speed": "km/h" if celsius else "mph",
        },
        "visual": {
            "kind": weather_kind(weather_code),
            "intensity": weather_intensity(weather_code),
        },
    }


class WeatherRequestHandler(BaseHTTPRequestHandler):
    server_version = "WeatherByZip/1.0"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/weather":
            self.handle_weather_api(parsed.query)
            return
        self.handle_static(parsed.path)

    def handle_weather_api(self, query: str) -> None:
        params = parse_qs(query)
        zip_code = params.get("zip", [""])[0]
        unit = params.get("unit", ["fahrenheit"])[0]
        celsius = unit == "celsius"

        try:
            payload = build_payload(zip_code, celsius)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except HTTPError as exc:
            if exc.code == HTTPStatus.NOT_FOUND:
                self.send_json(
                    {"error": f"ZIP code {zip_code} was not found."},
                    HTTPStatus.NOT_FOUND,
                )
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

    def handle_static(self, request_path: str) -> None:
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
    parser = argparse.ArgumentParser(description="Run the Weather by ZIP web app.")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface to bind.")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), WeatherRequestHandler)
    print(f"Weather app running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping weather app.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
