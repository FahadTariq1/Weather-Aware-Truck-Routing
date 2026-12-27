import json
import math
from datetime import datetime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response


from .checkpoints import checkpoints
from .weather import enrich
from .recommendation import recommend
from .grid import register


class Point(serializers.Serializer):
    timeZone = serializers.CharField(required=False, max_length=100)
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)

    def validate(self, attrs):
        if not all(math.isfinite(attrs[k]) for k in ("lat", "lng")):
            raise serializers.ValidationError("Invalid coordinates.")
        return attrs


class Trip(serializers.Serializer):
    origin = Point()
    destination = Point()
    departure = serializers.RegexField(r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")

    def validate(self, attrs):
        local = datetime.strptime(attrs["departure"], "%Y-%m-%dT%H:%M")
        origin = attrs["origin"]
        zone = origin.get("timeZone")
        # Older coordinate-only clients rely on HERE for the exact origin offset.
        try:
            tz = ZoneInfo(zone) if zone else dt_timezone(timedelta(hours=-12))
        except (ValueError, ZoneInfoNotFoundError):
            raise serializers.ValidationError("Invalid origin time zone.")
        instant = local.replace(tzinfo=tz).astimezone(dt_timezone.utc)
        if instant.astimezone(tz).replace(tzinfo=None) != local:
            raise serializers.ValidationError("This time does not exist at the origin. Choose another time.")
        if instant <= timezone.now():
            raise serializers.ValidationError("Choose a future departure in the origin's time zone.")
        if all(origin[k] == attrs["destination"][k] for k in ("lat","lng")):
            raise serializers.ValidationError("Choose two different locations.")
        return attrs


ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


def decode(encoded):
    """Decode HERE flexible polyline v1 delta coordinates for Leaflet."""
    position = 0

    def unsigned():
        nonlocal position
        total = 0
        for shift in range(0, 65, 5):
            value = ALPHABET.index(encoded[position])
            position += 1
            total |= (value & 31) << shift
            if value < 32:
                return total
        raise ValueError("Invalid varint")

    def delta():
        n = unsigned()
        return (n >> 1) ^ -(n & 1)

    if unsigned() != 1:
        raise ValueError("Unsupported polyline")
    header = unsigned()
    scale = 10 ** (header & 15)
    lat = lng = 0
    points = []
    while position < len(encoded):
        lat += delta()
        lng += delta()
        if (header >> 4) & 7:
            delta()
        if abs(lat) > 90 * scale or abs(lng) > 180 * scale:
            raise ValueError("Invalid coordinate")
        points.append([lat / scale, lng / scale])
    if len(points) < 2:
        raise ValueError("Missing geometry")
    return points


def parse_routes(payload, interval=None):
    results = []
    skipped = 0
    for route in payload["routes"]:
        sections = route["sections"]
        notices = [n for obj in [payload, route, *sections] for n in obj.get("notices", [])]
        if any(n.get("severity") == "critical" for n in notices):
            skipped += 1
            continue
        departure = datetime.fromisoformat(sections[0]["departure"]["time"])
        arrival = datetime.fromisoformat(sections[-1]["arrival"]["time"])
        if not departure.tzinfo or not arrival.tzinfo:
            raise ValueError("Missing time zone")
        if departure <= timezone.now():
            return Response({"detail": "Choose a future departure in the origin's time zone."}, status=400)
        parts = []
        geometry = []
        meters = seconds = 0
        for section in sections:
            points = decode(section["polyline"])
            parts.append((points, section))
            geometry.extend(points[1:] if geometry and geometry[-1] == points[0] else points)
            meters += section["summary"]["length"]
            seconds += section["summary"]["duration"]
        if any(item["geometry"] == geometry for item in results):
            continue
        results.append({
            "geometry": geometry, "miles": round(meters / 1609.344, 1),
            "seconds": seconds, "arrival": arrival.isoformat(),
            "departure": departure.isoformat(),
            "warnings": [n.get("title") or n.get("code") or "Routing notice" for n in notices],
        })
        if interval:
            results[-1]["checkpoints"] = checkpoints(parts, departure, arrival, interval)
        if len(results) == 3:
            break
    return Response({"routes": results, "excluded": skipped})


@api_view(["POST"])
def routes(request):
    return calculate(request, Trip)


class Analysis(Trip):
    interval = serializers.ChoiceField(choices=[10, 25, 50])
    load = serializers.FloatField(min_value=0)

    def validate_load(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Invalid load.")
        return value


@api_view(["POST"])
def analyze(request):
    return calculate(request, Analysis)


def calculate(request, serializer):
    trip = serializer(data=request.data)
    try:
        if not trip.is_valid():
            errors = trip.errors.get("non_field_errors")
            detail = str(errors[0]) if errors else "Check the locations, departure time, load and interval."
            return Response({"detail": detail}, status=400)
    except ValueError:
        return Response({"detail": "Invalid departure date."}, status=400)
    if not settings.HERE_API_KEY:
        return Response({"detail": "Configure HERE_API_KEY in backend/.env for routing."}, status=503)
    data = trip.validated_data
    params = {key: "{lat},{lng}".format(**data[key]) for key in ("origin", "destination")}
    params.update({"transportMode": "truck", "alternatives": 2,
                   "departureTime": data["departure"] + ":00",
                   "return": "polyline,summary", "apiKey": settings.HERE_API_KEY})
    if "interval" in data:
        params["spans"] = "length,duration,speedLimit"
    try:
        with urlopen("https://router.hereapi.com/v8/routes?" + urlencode(params), timeout=15) as result:
            response = parse_routes(json.load(result), data.get("interval"))
        if response.status_code == 200 and "interval" in data:
            enrich(response.data["routes"], data["load"])
            recommend(response.data)
            register(response.data, data["load"])
        return response
    except HTTPError as error:
        if error.code in (401, 403):
            return Response({"detail": "Check HERE credentials and Routing API access."}, status=502)
        if error.code == 429:
            return Response({"detail": "HERE rate limit reached. Try again later."}, status=429)
        if error.code == 400:
            return Response({"detail": "HERE rejected the trip. Check locations and departure."}, status=400)
    except OSError:
        return Response({"detail": "Cannot reach HERE Routing. Check the server network and retry."}, status=502)
    except (HTTPException, ValueError, TypeError, IndexError, KeyError, AttributeError):
        pass
    return Response({"detail": "Unable to retrieve truck routes. Try again later."}, status=502)
