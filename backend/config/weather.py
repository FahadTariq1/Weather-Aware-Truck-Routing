import json
import logging
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import lru_cache
from http.client import HTTPException
from math import isfinite
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.core.cache import cache
from django.utils import timezone

from .risk import assess

logger = logging.getLogger("django.weather")


def diagnostic_sample(row, eta, issues):
    """Aggregate errors per batch. Never log payloads, URLs or exception text."""
    try:
        hourly = row["hourly"]
        result = sample(hourly, eta, issues)
    except (KeyError, TypeError, IndexError, ValueError, AttributeError) as exc:
        issues["timestamp_mismatch" if isinstance(exc, ValueError) else
               "invalid_hourly_" + type(exc).__name__] += 1
        return None
    return result


def sample(hourly, eta, issues=None):
    # Instantaneous values bracket ETA. Precipitation is the preceding hour's total.
    base = eta.replace(minute=0, second=0, microsecond=0)
    fraction = (eta-base).total_seconds()/3600
    end = base + timedelta(hours=int(fraction > 0))
    times = hourly["time"]
    lo = times.index(base.strftime("%Y-%m-%dT%H:%M"))
    hi = times.index(end.strftime("%Y-%m-%dT%H:%M"))

    def read(key, i):
        values = hourly.get(key) or []
        value = values[i] if i < len(values) else None
        if isinstance(value, (int, float)) and isfinite(value) and (value >= 0 or key == "temperature_2m"):
            return value
        if issues is not None:
            issues["missing_" + key] += 1

    def interpolate(key):
        a, b = read(key, lo), read(key, hi)
        if None not in (a, b):
            return a+(b-a)*fraction

    rain, showers, snow = (read(key, hi) for key in ("rain", "showers", "snowfall"))
    return {"wind": interpolate("wind_speed_10m"), "temperature": interpolate("temperature_2m"),
            "rain": round((rain+showers)/25.4, 6) if None not in (rain, showers) else None,
            "snow": round(snow/2.54, 6) if snow is not None else None,
            "periodEnd": end.isoformat()}


def cache_key(key):
    return "forecast:" + ":".join(map(str, key))


def forecast_rows(keys, start, end, source="checkpoints"):
    params = {
        "latitude": ",".join(str(key[0]) for key in keys),
        "longitude": ",".join(str(key[1]) for key in keys),
        "start_date": start, "end_date": end,
        "hourly": "temperature_2m,wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph", "temperature_unit": "fahrenheit", "timezone": "GMT",
    }
    started = monotonic()
    status = None
    outcome = "ok"
    try:
        with urlopen("https://api.open-meteo.com/v1/forecast?"+urlencode(params), timeout=5) as response:
            status = getattr(response, "status", None)
            rows = json.load(response)
        if isinstance(rows, dict):
            rows = [rows]
        if not isinstance(rows, list) or len(rows) != len(keys):
            outcome = "row_count_mismatch"
            return []
        return rows
    except HTTPError as exc:
        status = exc.code
        outcome = "http_error"
    except (HTTPException, OSError, ValueError, TypeError) as exc:
        cause = exc.reason if isinstance(exc, URLError) else exc
        outcome = type(cause).__name__
    finally:
        if outcome != "ok" or source == "probe":
            logger.warning(
                "weather provider=open-meteo source=%s status=%s outcome=%s points=%d "
                "start=%s end=%s elapsed_ms=%d",
                source, status, outcome, len(keys), start, end, (monotonic()-started)*1000,
            )
    return []


@lru_cache(maxsize=1)
def probe():
    """Opt-in single public location test for deployments without shell access."""
    eta = (timezone.now()+timedelta(days=1)).replace(hour=14, minute=30, second=0, microsecond=0)
    rows = forecast_rows([(32.7767, -96.797)], eta.date(), eta.date(), "probe")
    if rows:
        issues = Counter()
        result = diagnostic_sample(rows[0], eta, issues)
        logger.warning("weather source=probe eta_utc=%s issues=%s measurements=%s",
                       eta.isoformat(), dict(issues), result)


def fetch(batch):
    keys = list(batch)
    dates = [datetime.fromisoformat(key[2]) for key in keys]
    end = min((max(dates)+timedelta(hours=1)).date(), timezone.now().date()+timedelta(days=15))
    rows = forecast_rows(keys, min(dates).date(), end)
    issues = Counter()
    for key, date, row in zip(keys, dates, rows):
        result = diagnostic_sample(row, date, issues)
        if result is None:
            continue
        cache.set(cache_key(key), result, 900)
        for cp in batch[key]:
            cp["weather"] = result
    if issues:
        logger.warning("weather source=checkpoints rows=%d issues=%s", len(rows), dict(issues))


def enrich(routes, load):
    if os.environ.get("WEATHER_PROBE") == "1":
        probe()
    pending = {}
    limit = timezone.now().date()+timedelta(days=15)
    for route in routes:
        for cp in route["checkpoints"]:
            key = (*[round(v, 5) for v in cp["point"]], cp["eta"])
            cp["weather"] = cache.get(cache_key(key)) or {}
            if not cp["weather"] and datetime.fromisoformat(cp["eta"]).date() <= limit:
                pending.setdefault(key, []).append(cp)
    items = sorted(pending.items(), key=lambda pair: pair[0][2])
    if items:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(fetch, (dict(items[i:i+50]) for i in range(0, len(items), 50))))
    for route in routes:
        for cp in route["checkpoints"]:
            cp.update(assess(cp["weather"], load))
        route["incomplete"] = any(cp["score"] is None for cp in route["checkpoints"])
        route["noTravel"] = any(cp["score"] == 5 for cp in route["checkpoints"])
    unknown = [cp for route in routes for cp in route["checkpoints"] if cp["score"] is None]
    if unknown:
        logger.warning("weather source=checkpoints unknown=%d outside_horizon=%d limit_utc=%s",
                       len(unknown), sum(datetime.fromisoformat(cp["eta"]).date() > limit
                                         for cp in unknown), limit)
