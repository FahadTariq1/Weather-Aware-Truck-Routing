import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from rest_framework.decorators import api_view
from rest_framework.response import Response


CITIES = [
    ("Dallas, TX", 32.7767, -96.7970),
    ("Houston, TX", 29.7604, -95.3698),
    ("Austin, TX", 30.2672, -97.7431),
    ("Fort Worth, TX", 32.7555, -97.3308),
    ("San Antonio, TX", 29.4241, -98.4936),
    ("Tyler, TX", 32.3513, -95.3011),
    ("Waco, TX", 31.5493, -97.1467),
    ("Springfield, IL", 39.7817, -89.6501),
    ("Springfield, MO", 37.2090, -93.2923),
]


@api_view(["GET"])
def geocode(request):
    query = request.query_params.get("q", "").strip()
    if not 3 <= len(query) <= 200:
        return Response({"detail": "Enter 3 to 200 characters."}, status=400)
    if not settings.HERE_API_KEY:
        results = [
            {"label": label, "lat": lat, "lng": lng, "timeZone": "America/Chicago"}
            for label, lat, lng in CITIES
            if query.casefold() in label.casefold()
        ]
        return Response({"source": "demo", "results": results})

    params = urlencode({"q": query, "in": "countryCode:USA", "limit": 5, "show": "tz",
                        "apiKey": settings.HERE_API_KEY})
    try:
        with urlopen("https://geocode.search.hereapi.com/v1/geocode?" + params,
                     timeout=4) as response:
            items = json.load(response)["items"]
        results = []
        for item in items:
            label = item.get("title")
            point = item.get("position") or {}
            if not label or "lat" not in point or "lng" not in point:
                continue
            lat, lng = float(point["lat"]), float(point["lng"])
            if -90 <= lat <= 90 and -180 <= lng <= 180:
                result = {"label": label, "lat": lat, "lng": lng}
                zone = (item.get("timeZone") or {}).get("name")
                if zone:
                    result["timeZone"] = zone
                results.append(result)
        return Response({"source": "HERE", "results": results})
    except HTTPError as error:
        if error.code == 429:
            return Response({"detail": "Search limit reached. Try again later."}, status=429)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return Response({"detail": "Address search unavailable. Try again later."}, status=502)
