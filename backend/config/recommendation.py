from fractions import Fraction

from .risk import LEVELS


def summarize(route):
    """Accumulate thousandths of a mile to keep equal routes tied exactly."""
    totals = dict.fromkeys([*LEVELS, "Unknown"], 0)
    stops = route["checkpoints"]
    for left, right in zip(stops, stops[1:]):
        scores = (left["score"], right["score"])
        label = "Unknown" if None in scores else LEVELS[max(scores)-1]
        distance = round(right["miles"] * 1000) - round(left["miles"] * 1000)
        totals[label] += distance

    route["riskMiles"] = {name: distance/1000 for name, distance in totals.items()}
    route["averageRisk"] = None
    route["rank"] = None
    distance = sum(totals.values())
    if route["incomplete"] or not distance:
        return None
    weighted = sum(score * totals[name] for score, name in enumerate(LEVELS, 1))
    average = Fraction(weighted, distance)
    route["averageRisk"] = round(float(average), 3)
    if route["noTravel"]:
        return None
    return totals["Severe"], totals["High"], average, route["seconds"]


def recommend(data):
    eligible = []
    for index, route in enumerate(data["routes"]):
        key = summarize(route)
        if key is not None:
            eligible.append((key, index))
    eligible.sort()
    for rank, (_, index) in enumerate(eligible, 1):
        data["routes"][index]["rank"] = rank

    data["recommended"] = None
    if not eligible:
        data["reason"] = "No eligible route. Review the warnings or choose another departure time."
        return
    best, data["recommended"] = eligible[0]
    if len(eligible) == 1:
        data["reason"] = "Only eligible route with complete forecasts and no No Travel checkpoints."
        return
    second = eligible[1][0]
    reasons = ["Fewer severe miles", "Fewer high miles", "Lower distance-weighted risk",
               "Shorter travel time"]
    for i, reason in enumerate(reasons):
        if best[i] != second[i]:
            data["reason"] = reason + " than the next eligible route."
            return
    data["reason"] = "Tied on all four criteria. Showing the first route returned by HERE."
