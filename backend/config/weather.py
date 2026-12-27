import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from http.client import HTTPException
from math import isfinite
from urllib.parse import urlencode
from urllib.request import urlopen

from django.core.cache import cache
from django.utils import timezone

from .risk import assess


def sample(hourly, eta):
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


def forecast_rows(keys, start, end):
    params = {
        "latitude": ",".join(str(key[0]) for key in keys),
        "longitude": ",".join(str(key[1]) for key in keys),
        "start_date": start, "end_date": end,
        "hourly": "temperature_2m,wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph", "temperature_unit": "fahrenheit", "timezone": "GMT",
    }
    try:
        with urlopen("https://api.open-meteo.com/v1/forecast?"+urlencode(params), timeout=5) as response:
            rows = json.load(response)
        if isinstance(rows, dict):
            rows = [rows]
        return rows if isinstance(rows, list) and len(rows) == len(keys) else []
    except (HTTPException, OSError, ValueError, TypeError):
        return []


def fetch(batch):
    keys = list(batch)
    dates = [datetime.fromisoformat(key[2]) for key in keys]
    end = min((max(dates)+timedelta(hours=1)).date(), timezone.now().date()+timedelta(days=15))
    rows = forecast_rows(keys, min(dates).date(), end)
    for key, date, row in zip(keys, dates, rows):
        try:
            result = sample(row["hourly"], date)
        except (KeyError, ValueError, IndexError, TypeError, AttributeError):
            continue
        cache.set(cache_key(key), result, 900)
        for cp in batch[key]:
            cp["weather"] = result


def enrich(routes, load):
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
