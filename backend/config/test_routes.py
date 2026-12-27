import json
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase, override_settings

from .routing import decode


def section(polyline="BFoz5xJ67i1B1B7PzIhaxL7Y"):
    return {
        "departure": {"time": "2090-05-01T08:00:00-05:00"},
        "arrival": {"time": "2090-05-01T09:30:00-04:00"},
        "summary": {"length": 1609, "duration": 1800},
        "polyline": polyline,
    }


@override_settings(HERE_API_KEY="test")
class RoutingTests(SimpleTestCase):
    trip = {"origin": {"lat": 32, "lng": -97}, "destination": {"lat": 30, "lng": -95},
            "departure": "2090-05-01T08:00"}

    def post(self, **changes):
        return self.client.post("/api/routes/", {**self.trip, **changes}, content_type="application/json")

    def test_decode(self):
        points = decode(section()["polyline"])
        self.assertEqual(len(points), 4)
        self.assertEqual(points[0], [50.10228, 8.69821])
        self.assertEqual(points[-1], [50.09878, 8.68752])

    @patch("config.routing.urlopen")
    def test_alternatives(self, fetch):
        routes = [{"sections": [section(), section()]},
                  {"sections": [section("BFAAEE")]},
                  {"sections": [section("BFAAGG")]}]
        fetch.return_value = BytesIO(json.dumps({"routes": routes}).encode())
        result = self.post().json()["routes"]
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["seconds"], 3600)
        self.assertEqual(result[0]["miles"], 2)
        self.assertEqual(result[0]["arrival"], section()["arrival"]["time"])
        params = parse_qs(urlsplit(fetch.call_args.args[0]).query)
        self.assertEqual(params["alternatives"], ["2"])
        self.assertEqual(params["transportMode"], ["truck"])
        self.assertEqual(params["departureTime"], ["2090-05-01T08:00:00"])

    @patch("config.routing.urlopen")
    def test_fewer(self, fetch):
        route = {"sections": [section()]}
        blocked = {"sections": [{**section(), "notices": [{"severity":"critical"}]}]}
        fetch.return_value = BytesIO(json.dumps({"routes":[route,route,blocked]}).encode())
        data = self.post().json()
        self.assertEqual(len(data["routes"]), 1)
        self.assertEqual(data["excluded"], 1)

    @patch("config.routing.urlopen")
    def test_errors(self, fetch):
        self.assertEqual(self.post(origin=self.trip["destination"]).status_code, 400)
        self.assertEqual(self.post(departure="2090-02-31T08:00").status_code, 400)
        fetch.assert_not_called()
        fetch.return_value = BytesIO(b'{"routes":[]}')
        self.assertEqual(self.post().json()["routes"], [])
        fetch.side_effect = TimeoutError()
        self.assertEqual(self.post().status_code, 502)

    @override_settings(HERE_API_KEY="")
    def test_missing_key(self):
        self.assertEqual(self.post().status_code, 503)

    @patch("config.routing.urlopen")
    @patch("config.routing.timezone.now")
    def test_past_times_rejected_before_routing(self, clock, fetch):
        from datetime import datetime
        clock.return_value = datetime.fromisoformat("2030-01-02T18:30:00+00:00")
        origin = dict(self.trip["origin"], timeZone="America/Chicago")
        for departure in ["2030-01-01T23:59","2030-01-02T12:29","2030-01-02T12:30"]:
            result = self.post(origin=origin, departure=departure)
            self.assertEqual(result.status_code, 400)
            self.assertIn("future", result.json()["detail"])
        self.assertEqual(self.post(origin=origin, departure="2030-03-10T02:30").status_code,400)
        fetch.assert_not_called()
        fetch.return_value = BytesIO(b'{"routes":[]}')
        self.assertEqual(self.post(origin=origin, departure="2030-01-02T12:31").status_code,200)
