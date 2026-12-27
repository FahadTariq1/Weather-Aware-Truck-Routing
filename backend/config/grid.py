from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import ceil, cos, floor, hypot, radians
from uuid import uuid4

from django.core.cache import cache
from django.utils.timezone import now
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .risk import assess
from .weather import diagnostic_sample, forecast_rows, logger


def corridor(routes):
    """Rasterize route lines on a local miles grid, buffering by 25 miles."""
    origin = routes[0]["geometry"][0]
    lat_scale = 69
    lng_scale = lat_scale * max(.1, cos(radians(origin[0])))
    step = 10
    while True:
        cells = set()
        radius = ceil(25/step)
        for route in routes:
            prev = None
            for lat, lng in route["geometry"]:
                x, y = (lng-origin[1])*lng_scale, (lat-origin[0])*lat_scale
                a, b = prev or (x, y)
                prev = x, y
                count = max(1, ceil(hypot(x-a, y-b)*3/step))
                for n in range(1, count+1):
                    cx = round((a+(x-a)*n/count)/step)
                    cy = round((b+(y-b)*n/count)/step)
                    cells.add((cx, cy))
        buffered = {(x+i, y+j) for x, y in cells
                    for i in range(-radius, radius+1) for j in range(-radius, radius+1)
                    if hypot(i, j)*step <= 25+step/2}
        if len(buffered) <= 200:
            break
        step += 5
    height, width = step/lat_scale, step/lng_scale
    points = [[round(origin[0]+y*height, 5), round(origin[1]+x*width, 5)]
              for x, y in sorted(buffered)]
    return dict(points=points, size=[height, width], spacing=step)


def register(data, load):
    if not data["routes"]:
        return
    key = uuid4().hex
    grid = corridor(data["routes"])
    grid.update(load=load, departure=data["routes"][0]["departure"])
    cache.set("corridor:"+key, grid, 1800)
    data["gridId"] = key


def forecast_grid(grid):
    start = datetime.fromisoformat(grid["departure"]).astimezone(timezone.utc)
    hours = [start+timedelta(hours=i) for i in range(49)]
    points = grid["points"]
    values = [[None]*49 for _ in points]
    limit = now().date()+timedelta(days=15)
    if start.date() <= limit:
        def batch(index):
            group = points[index:index+50]
            end = min(limit, (hours[-1]+timedelta(hours=1)).date())
            rows = forecast_rows(group, start.date(), end, "grid")
            issues = Counter()
            for j, row in enumerate(rows):
                for i, hour in enumerate(hours):
                    weather = diagnostic_sample(row, hour, issues)
                    if weather is None:
                        continue
                    values[index+j][i] = assess(weather, grid["load"])["score"]
            if issues:
                logger.warning("weather source=grid rows=%d issues=%s", len(rows), dict(issues))

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(batch, range(0, len(points), 50)))
    if not any(any(row) for row in values):
        logger.warning("weather source=grid all_null=true start_utc=%s limit_utc=%s points=%d",
                       start.date(), limit, len(points))
    return dict(points=points, size=grid["size"], spacing=grid["spacing"],
                hours=[h.isoformat() for h in hours], scores=values)


@api_view(["GET"])
def weather_grid(request):
    key = request.query_params.get("id", "")
    if len(key) != 32 or not key.isalnum():
        return Response({"detail": "A valid trip ID is required."}, status=400)
    grid = cache.get("corridor:"+key)
    if grid is None:
        return Response({"detail": "Forecast session expired. Refresh routes."}, status=410)
    result = cache.get("grid:"+key)
    if result is None:
        result = forecast_grid(grid)
        if any(any(scores) for scores in result["scores"]):
            cache.set("grid:"+key, result, 900)
    return Response(result)
