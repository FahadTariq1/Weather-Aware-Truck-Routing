from io import BytesIO
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings


class HealthTests(SimpleTestCase):
    def test_health(self):
        origin = "http://localhost:5173"
        response = self.client.get("/api/health/", HTTP_ORIGIN=origin)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response["Access-Control-Allow-Origin"], origin)

    def test_untrusted_origin(self):
        response = self.client.get("/api/health/", HTTP_ORIGIN="https://example.org")
        self.assertNotIn("Access-Control-Allow-Origin", response)


class GeocodeTests(SimpleTestCase):
    @override_settings(HERE_API_KEY="")
    def test_demo(self):
        self.assertEqual(self.client.get("/api/geocode/?q=ab").status_code, 400)
        self.assertEqual(self.client.get("/api/geocode/?q=zzz").json()["results"], [])
        data = self.client.get("/api/geocode/?q=springfield").json()
        self.assertEqual(data["source"], "demo")
        self.assertEqual(len(data["results"]), 2)

    @override_settings(HERE_API_KEY="test-secret")
    @patch("config.geocoding.urlopen")
    def test_provider(self, fetch):
        fetch.return_value = BytesIO(b'{"items":[{"title":"Dallas","position":{"lat":32,"lng":-97}},{}]}')
        data = self.client.get("/api/geocode/", {"q":"Dallas & TX"}).json()
        self.assertEqual(data["results"], [{"label":"Dallas","lat":32,"lng":-97}])
        self.assertIn("Dallas+%26+TX", fetch.call_args.args[0])
        self.assertIn("countryCode%3AUSA", fetch.call_args.args[0])
        self.assertNotIn("test-secret", str(data))

    @override_settings(HERE_API_KEY="test-secret")
    @patch("config.geocoding.urlopen", side_effect=TimeoutError("test-secret"))
    def test_unavailable(self, fetch):
        response = self.client.get("/api/geocode/?q=Dallas")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(b"test-secret", response.content)
