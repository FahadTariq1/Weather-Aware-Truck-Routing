from datetime import timedelta, timezone
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from django.utils.timezone import now

from .grid import corridor, register


class GridTests(SimpleTestCase):
    def setUp(self):
        self.start = (now()+timedelta(days=1)).astimezone(timezone.utc).replace(
            minute=0, second=0, microsecond=0)
        self.data = {"routes": [{"departure": self.start.isoformat(),
                                 "geometry": [[32,-97], [31.8,-96.9]]}]}
        register(self.data, 31000)
        self.params = {"id": self.data["gridId"]}
        self.addCleanup(cache.delete, "grid:"+self.params["id"])
        self.addCleanup(cache.delete, "corridor:"+self.params["id"])

    def test_scale(self):
        grid = corridor([{"geometry": [[33,-118],[36,-97],[41,-74]]}])
        self.assertLessEqual(len(grid["points"]), 200)
        self.assertGreater(grid["spacing"], 10)

    def test_bad_id(self):
        self.assertEqual(self.client.get("/api/weather-grid/").status_code, 400)
        self.assertEqual(self.client.get("/api/weather-grid/", {"id":"a"*32}).status_code, 410)

    @patch("config.grid.forecast_rows")
    def test_forecast(self, fetch):
        times = [(self.start+timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(49)]
        hourly = {"time": times, "wind_speed_10m": [15]*48+[48], "rain":[0]*49,
                  "showers":[0]*49, "snowfall":[0]*49}
        fetch.side_effect = lambda coords, *args: [{"hourly":hourly}]*len(coords)
        result = self.client.get("/api/weather-grid/", self.params).json()
        self.assertEqual(result["spacing"], 10)
        self.assertEqual(len(result["hours"]), 49)
        self.assertEqual(len(result["points"]), len(result["scores"]))
        self.assertEqual(result["scores"][0], [1]*48+[5])
        count = fetch.call_count
        self.assertEqual(result, self.client.get("/api/weather-grid/", self.params).json())
        self.assertEqual(count, fetch.call_count)

    @patch("config.grid.forecast_rows", return_value=[])
    def test_forecast_outage(self, fetch):
        result = self.client.get("/api/weather-grid/", self.params).json()
        self.assertEqual(result["scores"][0], [None]*49)
        self.assertNotIn("recommended", result)
