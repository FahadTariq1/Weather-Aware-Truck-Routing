from datetime import datetime, timedelta, timezone
from math import cos, hypot, radians

MILE = 1609.344


def edges(points, section):
    """Distribute HERE span mileage and time over the shape of each road."""
    spans = section.get("spans") or [dict(section["summary"], offset=0)]
    total_length = sum(s["length"] for s in spans)
    total_time = sum(s["duration"] for s in spans)
    summary = section["summary"]
    for i, span in enumerate(spans):
        end = spans[i+1]["offset"] if i+1 < len(spans) else len(points)-1
        start = span["offset"]
        lengths = []
        for j in range(start, end):
            a, b = points[j], points[j+1]
            lengths.append(hypot(b[0]-a[0], (b[1]-a[1])*cos(radians((a[0]+b[0])/2))))
        distance = sum(lengths)
        meters = summary["length"] * span["length"] / (total_length or 1)
        seconds = summary["duration"] * (span["duration"]/total_time if total_time
                                        else span["length"]/(total_length or 1))
        if not distance:
            yield points[start], points[end], meters, seconds
            continue
        for j, length in enumerate(lengths, start):
            fraction = length/distance
            yield points[j], points[j+1], meters*fraction, seconds*fraction


def checkpoints(parts, departure, arrival, interval):
    start = departure.astimezone(timezone.utc)
    result = []

    def add(point, miles, eta):
        result.append({"point": point, "miles": round(miles, 3),
                       "eta": eta.astimezone(timezone.utc).isoformat()})

    add(parts[0][0][0], 0, start)
    traveled = elapsed = 0
    target = interval
    total = sum(section["summary"]["length"] for _, section in parts)
    for points, section in parts:
        for a, b, length, duration in edges(points, section):
            while length and target*MILE <= traveled+length and target*MILE < total-0.001:
                ratio = (target*MILE-traveled)/length
                point = [x+(y-x)*ratio for x, y in zip(a, b)]
                add(point, target, start+timedelta(seconds=round(elapsed+duration*ratio)))
                target += interval
            traveled += length
            elapsed += duration
    add(parts[-1][0][-1], total/MILE, arrival)
    return result
