"""MCP Tool: get_weather — NOAA National Weather Service (api.weather.gov)."""

from __future__ import annotations

import os
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

NWS_ORIGIN = "https://api.weather.gov"
# Default to Newark, NJ (40.7357° N, 74.1724° W). Override via env vars.
DEFAULT_LAT = float(os.getenv("DEFAULT_WEATHER_LAT", "40.7357"))
DEFAULT_LON = float(os.getenv("DEFAULT_WEATHER_LON", "-74.1724"))
# NWS requires a descriptive User-Agent. Override with WEATHER_USER_AGENT in production.
DEFAULT_UA = os.getenv(
    "WEATHER_USER_AGENT",
    "(CBC-Hackathon-AI-Stylist; contact=noreply@example.com)",
)


def _nws_headers() -> dict[str, str]:
    return {
        "User-Agent": DEFAULT_UA,
        "Accept": "application/geo+json",
    }


def _pick_coords(latitude: float | None, longitude: float | None) -> tuple[float, float]:
    if latitude is None and longitude is None:
        return DEFAULT_LAT, DEFAULT_LON
    if latitude is None or longitude is None:
        raise ValueError("Provide both latitude and longitude, or omit both for the default location.")
    lat, lon = float(latitude), float(longitude)
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise ValueError("latitude must be in [-90, 90] and longitude in [-180, 180]")
    return lat, lon


def _period_summary(p: dict[str, Any]) -> dict[str, Any]:
    pop = p.get("probabilityOfPrecipitation") or {}
    pop_val = pop.get("value") if isinstance(pop, dict) else None
    return {
        "name": p.get("name"),
        "start_time": p.get("startTime"),
        "is_daytime": p.get("isDaytime"),
        "temperature_f": p.get("temperature"),
        "temperature_unit": p.get("temperatureUnit"),
        "wind_speed": p.get("windSpeed"),
        "wind_direction": p.get("windDirection"),
        "short_forecast": p.get("shortForecast"),
        "detailed_forecast": p.get("detailedForecast"),
        "precipitation_chance_percent": pop_val,
    }


def get_weather(latitude: float | None = None, longitude: float | None = None) -> dict:
    """Fetch forecast from api.weather.gov for outfit decisions.

    Calls ``GET /points/{latitude},{longitude}`` then follows ``properties.forecast``.
    When latitude or longitude is omitted, uses ``DEFAULT_WEATHER_LAT`` /
    ``DEFAULT_WEATHER_LON`` (Washington, DC by default). NWS only serves United States
    locations.

    Returns structured fields for the model; on failure includes ``error``.
    """
    try:
        lat, lon = _pick_coords(latitude, longitude)
    except ValueError as exc:
        return {"error": str(exc), "source": "api.weather.gov"}

    points_url = f"{NWS_ORIGIN}/points/{lat},{lon}"
    area = ""
    grid_id: str | None = None
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(points_url, headers=_nws_headers())
            if r.status_code == 404:
                return {
                    "error": "No forecast for this location (NWS covers USA only).",
                    "requested_latitude": lat,
                    "requested_longitude": lon,
                    "source": "api.weather.gov",
                }
            r.raise_for_status()
            points = r.json()

            props = points.get("properties") or {}
            grid_id = props.get("gridId")
            forecast_href = props.get("forecast")
            if not forecast_href:
                return {
                    "error": "NWS points response missing forecast URL",
                    "source": "api.weather.gov",
                    "grid_id": grid_id,
                }

            rel = (props.get("relativeLocation") or {}).get("properties") or {}
            area = ", ".join(x for x in (rel.get("city"), rel.get("state")) if x)

            fr = client.get(forecast_href, headers=_nws_headers())
            fr.raise_for_status()
            forecast = fr.json()
    except httpx.HTTPError as exc:
        return {
            "error": f"Weather service request failed: {exc}",
            "source": "api.weather.gov",
        }

    periods = (forecast.get("properties") or {}).get("periods") or []
    if not periods:
        return {
            "error": "Empty forecast periods",
            "area": area or None,
            "grid_id": grid_id,
            "source": "api.weather.gov",
        }

    current = periods[0]
    upcoming = [_period_summary(p) for p in periods[1:4]]
    pop = current.get("probabilityOfPrecipitation") or {}
    pop_val = pop.get("value") if isinstance(pop, dict) else None

    return {
        "source": "api.weather.gov",
        "area": area or grid_id,
        "requested_latitude": lat,
        "requested_longitude": lon,
        "temperature_f": current.get("temperature"),
        "temperature_unit": current.get("temperatureUnit"),
        "condition": current.get("shortForecast"),
        "detailed_forecast": current.get("detailedForecast"),
        "wind_speed": current.get("windSpeed"),
        "wind_direction": current.get("windDirection"),
        "is_daytime": current.get("isDaytime"),
        "period_name": current.get("name"),
        "precipitation_chance_percent": pop_val,
        "upcoming_periods": upcoming,
    }
