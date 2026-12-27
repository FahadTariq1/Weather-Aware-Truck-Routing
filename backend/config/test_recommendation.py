from django.test import SimpleTestCase

from .recommendation import recommend


def route(*scores, seconds=3600):
    return {
        "seconds": seconds,
        "checkpoints": [{"miles": i*10, "score": score} for i, score in enumerate(scores)],
        "noTravel": 5 in scores, "incomplete": None in scores
    }


class RecommendationTests(SimpleTestCase):
    def test_priority(self):
        for winner, loser in [
            (route(3, 3, 3), route(1, 1, 4, seconds=1)),
            (route(2, 2, 2), route(1, 1, 3, seconds=1)),
            (route(1, 1, 1), route(1, 1, 2, seconds=1)),
            (route(2, 2, seconds=15), route(2, 2, seconds=20))
        ]:
            data = {"routes": [loser, winner]}
            recommend(data)
            self.assertEqual(data["recommended"], 1)
            self.assertEqual([r["rank"] for r in data["routes"]], [2, 1])

    def test_distance_weighting(self):
        r = route(1, 1, 4)
        r["checkpoints"][-1]["miles"] = 12.5
        data = {"routes": [r]}
        recommend(data)
        self.assertEqual(r["riskMiles"]["Severe"], 2.5)
        self.assertEqual(r["averageRisk"], 1.6)

    def test_exclusions(self):
        data = {"routes": [route(1, None), route(5, 1)]}
        recommend(data)
        self.assertIsNone(data["recommended"])
        self.assertIsNone(data["routes"][0]["averageRisk"])
        data["routes"].append(route(3, 4))
        recommend(data)
        self.assertEqual(data["recommended"], 2)
        self.assertIsNone(data["routes"][1]["rank"])

    def test_stable_tie(self):
        data = {"routes": [route(2, 2), route(2, 2)]}
        recommend(data)
        self.assertEqual(data["recommended"], 0)
        self.assertIn("Tied", data["reason"])
