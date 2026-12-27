import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from .checkpoints import checkpoints, MILE
from .risk import assess
from .weather import sample
from .test_routes import section


class RiskTests(SimpleTestCase):
    def test_boundaries(self):
        thresholds = {
            "wind": [25, 35, 45, 55],
            "rain": [.10, .25, .50, 1],
            "snow": [.5, 1, 2, 3],
        }
        for field, limits in thresholds.items():
            for i, limit in enumerate(limits, 1):
                for diff in [-.001, 0, .001]:
                    data = dict(wind=0, rain=0, snow=0)
                    data[field] = limit+diff
                    upper = diff > 0 or diff == 0 and (i < 4 or field == "wind")
                    self.assertEqual(assess(data, 0)["score"], i+int(upper), data)

    def test_load(self):
        for wind, load, score in [(35,40000,3),(35,40001,4),(45,30000,4),
                                  (45,30001,5),(55,0,5),(34.99,50000,2)]:
            self.assertEqual(assess(dict(wind=wind,rain=0,snow=0),load)["score"],score)
        self.assertEqual(assess(dict(wind=30,rain=.7,snow=4),10)["score"],5)
        self.assertEqual(assess({"wind":55},0)["score"],5)
        self.assertIsNone(assess({"wind":20},0)["score"])


class CheckpointTests(SimpleTestCase):
    def test_intervals(self):
        start = datetime(2030,1,1,23,30,tzinfo=timezone.utc)
        end = start+timedelta(hours=2)
        points = [[30,-98],[30,-97],[31,-97]]
        data = {"summary":{"duration":7200,"length":50*MILE},
                "spans":[{"offset":0,"duration":1800,"length":25*MILE},
                         {"offset":1,"duration":5400,"length":25*MILE}]}
        for interval, count in [(10,6),(25,3),(50,2)]:
            result = checkpoints([(points,data)],start,end,interval)
            self.assertEqual(len(result),count)
            self.assertEqual(result[-1]["eta"],end.isoformat())
            self.assertEqual(result[-1]["point"],points[-1])
            if interval == 25:
                self.assertEqual(result[1]["point"],points[1])
                self.assertEqual(result[1]["eta"],"2030-01-02T00:00:00+00:00")
        data = {"summary":{"duration":7200,"length":23*MILE}}
        for step, miles in [(10,[0,10,20,23]),(50,[0,23])]:
            self.assertEqual([c["miles"] for c in checkpoints([(points,data)],start,end,step)],miles)

    def test_weather_period(self):
        data = {"time":["2030-01-01T23:00","2030-01-02T00:00"],
                "wind_speed_10m":[20,50],"temperature_2m":[50,60],
                "rain":[0,10],"showers":[0,2.7],"snowfall":[0,2.54]}
        start = datetime(2030,1,1,23,0,tzinfo=timezone.utc)
        self.assertEqual(sample(data,start)["rain"],0)
        row = sample(data,start+timedelta(minutes=30))
        self.assertEqual([row[k] for k in ("rain","snow","wind","temperature")],[.5,1,35,55])


@override_settings(HERE_API_KEY="mock")
class IntegrationTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        date = (datetime.now(timezone.utc)+timedelta(days=2)).date().isoformat()
        self.trip = {"origin":{"lat":32,"lng":-97},"destination":{"lat":31,"lng":-96},
                     "departure":date+"T08:00","interval":10,"load":31000}
        road = section()
        road["departure"]["time"] = date+"T08:00:00+00:00"
        road["arrival"]["time"] = date+"T08:30:00+00:00"
        road["summary"]["length"] = 12*MILE
        self.routing = {"routes":[{"sections":[road]}]}
        self.hourly = {"time":[date+"T08:00",date+"T09:00"],"wind_speed_10m":[45,45],
                       "rain":[0,0],"showers":[0,0],"snowfall":[0,0]}

    def post(self, **kwargs):
        return self.client.post("/api/trip-analysis/",{**self.trip,**kwargs},content_type="application/json")

    @patch("config.routing.urlopen")
    @patch("config.weather.urlopen")
    def test_cached_analysis(self, weather, routing):
        routing.side_effect=lambda *args,**kw: BytesIO(json.dumps(self.routing).encode())
        weather.return_value=BytesIO(json.dumps([{"hourly":self.hourly}]*3).encode())
        self.assertEqual(self.post(load=-1).status_code,400)
        self.assertEqual(self.post(interval=15).status_code,400)
        route=self.post().json()["routes"][0]
        self.assertTrue(route["noTravel"])
        self.assertEqual(len(route["checkpoints"]),3)
        self.assertEqual(self.post(load=30000).json()["routes"][0]["checkpoints"][1]["risk"],"Severe")
        self.assertEqual(weather.call_count,1)

    @patch("config.routing.urlopen")
    @patch("config.weather.urlopen",side_effect=TimeoutError())
    def test_weather_outage(self, weather, routing):
        routing.return_value=BytesIO(json.dumps(self.routing).encode())
        route=self.post().json()["routes"][0]
        self.assertTrue(route["incomplete"])
        self.assertEqual(route["checkpoints"][1]["risk"],"Unknown")
        self.assertTrue(route["geometry"])

    @patch("config.routing.urlopen")
    @patch("config.weather.urlopen")
    def test_trip_to_grid(self, weather, routing):
        routing.return_value = BytesIO(json.dumps(self.routing).encode())
        def forecast(url, **kwargs):
            from urllib.parse import parse_qs, urlsplit
            params = parse_qs(urlsplit(url).query)
            count = len(params["latitude"][0].split(","))
            return BytesIO(json.dumps([{"hourly":self.hourly}]*count).encode())
        weather.side_effect = forecast
        data = self.post(load=30000).json()
        self.assertEqual(data["recommended"],0)
        self.assertEqual(data["routes"][0]["riskMiles"]["Severe"],12)
        self.assertEqual(data["routes"][0]["averageRisk"],4)
        grid = self.client.get("/api/weather-grid/", {"id":data["gridId"]}).json()
        self.assertEqual(grid["scores"][0][0],4)
        self.assertIsNone(grid["scores"][0][-1])
