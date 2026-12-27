from bisect import bisect_right

LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]


def assess(weather, load):
    wind, rain, snow = (weather.get(k) for k in ("wind", "rain", "snow"))
    risks = {}
    if wind is not None:
        score = bisect_right([25, 35, 45, 55], wind)
        label = "Wind"
        if 45 <= wind < 55 and load > 30000:
            score, label = 4, "Wind with load over 30,000 lb"
        elif 35 <= wind < 45 and load > 40000:
            score, label = 3, "Wind with load over 40,000 lb"
        risks[label] = score
    if rain is not None:
        risks["Rain"] = 4 if rain > 1 else bisect_right([.1, .25, .5], rain)
    if snow is not None:
        risks["Snow"] = 4 if snow > 3 else bisect_right([.5, 1, 2], snow)
    peak = max(risks.values(), default=-1)
    reasons = [name for name, value in risks.items() if value == peak and peak > 0]
    if len(risks) < 3 and peak != 4:
        return {"risk": "Unknown", "score": None, "reasons": ["Incomplete forecast"] + reasons}
    return {"risk": LEVELS[peak], "score": peak+1, "reasons": reasons}
