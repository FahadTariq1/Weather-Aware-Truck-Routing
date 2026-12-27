from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import HTTPError

from django.test import SimpleTestCase

from .weather import probe


class WeatherProbeTests(SimpleTestCase):
    def setUp(self):
        probe.cache_clear()
        self.addCleanup(probe.cache_clear)

    @patch("config.weather.urlopen")
    def test_status_only_and_once_per_process(self, fetch):
        fetch.side_effect = HTTPError("https://invalid.example/?key=PRIVATE", 429,
                                      "PRIVATE", {}, BytesIO(b"PRIVATE"))
        with self.assertLogs("django.weather", level="WARNING") as logs:
            probe()
            probe()
        fetch.assert_called_once()
        self.assertIn("status=429", logs.output[0])
        self.assertNotIn("PRIVATE", str(logs.output))

    @patch("config.weather.urlopen")
    def test_time_mismatch_does_not_log_body(self, fetch):
        fetch.return_value = BytesIO(json.dumps({
            "hourly": {"time": ["PRIVATE"]}, "other": "PRIVATE"
        }).encode())
        fetch.return_value.status = 200
        with self.assertLogs("django.weather", level="WARNING") as logs:
            probe()
        self.assertIn("status=200", logs.output[0])
        self.assertIn("timestamp_mismatch", logs.output[-1])
        self.assertNotIn("PRIVATE", str(logs.output))
