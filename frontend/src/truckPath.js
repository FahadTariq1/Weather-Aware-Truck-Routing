// Work in fixed-zoom map coordinates so zooming never changes trip progress.
export function truckPath(points) {
  const distances = [0]
  for (let i = 1; i < points.length; i++) {
    const a = points[i-1], b = points[i]
    distances.push(distances[i-1] + Math.hypot(b.x-a.x, b.y-a.y))
  }
  const total = distances.at(-1)
  if (!total) return null

  function position(distance) {
    if (distance <= 0) return points[0]
    if (distance >= total) return points.at(-1)
    let lo = 0, hi = points.length-1
    while (hi-lo > 1) {
      const mid = (lo+hi) >> 1
      if (distances[mid] <= distance) lo = mid
      else hi = mid
    }
    const t = (distance-distances[lo]) / (distances[hi]-distances[lo])
    const a = points[lo], b = points[hi]
    return {x:a.x+(b.x-a.x)*t, y:a.y+(b.y-a.y)*t}
  }

  return (progress, lookAhead) => {
    const distance = total * progress
    const a = position(distance-lookAhead)
    const b = position(distance+lookAhead)
    return {...position(distance), angle:Math.atan2(b.y-a.y,b.x-a.x)}
  }
}
