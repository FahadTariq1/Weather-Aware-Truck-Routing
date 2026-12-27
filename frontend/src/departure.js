// A minute picker must advance to the next whole minute, including at midnight.
export function earliestDeparture(zone, now = Date.now()) {
  if (!zone) return null
  const next = Math.floor(now / 60000) * 60000 + 60000
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
    }).formatToParts(next)
    const {year, month, day, hour, minute} = Object.fromEntries(parts.map(p => [p.type, p.value]))
    return {date: year+'-'+month+'-'+day, time: hour+':'+minute}
  } catch {
    // A browser without the selected zone delegates validation to Django.
    return null
  }
}

export function tooEarly(settings, limit) {
  return !!limit && (settings.date < limit.date ||
    (settings.date === limit.date && settings.time < limit.time))
}

export function defaultDate(zone) {
  const today = earliestDeparture(zone, Date.now()-60000).date
  const day = new Date(today+'T00:00:00Z')
  day.setUTCDate(day.getUTCDate()+1)
  return day.toISOString().slice(0,10)
}
