import React from 'react'

export const risks = {
  Low:'#42d99c', Moderate:'#fbd04a', High:'#ff943d', Severe:'#ff5a64',
  'No Travel':'#bc93ff', Unknown:'#adbacb'
}

export function arrival(cp){
  return new Date(cp.eta).toLocaleString([],{
    month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZoneName:'short'
  })
}

export function conditions(cp){
  const w=cp.weather
  const show=(n,unit,precision=1)=>n==null?'—':+n.toFixed(precision)+' '+unit
  return [
    show(w.temperature,'°F'), 'Wind '+show(w.wind,'mph'),
    'Rain '+show(w.rain,'in/h',3), 'Snow '+show(w.snow,'in/h',3)
  ]
}

export function title(cp,i,count){
  const label=i===0?'Origin':i===count-1?'Destination':'Stop '+i
  return label+' · '+(+cp.miles.toFixed(1))+' mi'
}

export function Checkpoints({route,focus}){
  return <section className="stops">
    <div className="bar"><h3>{route.checkpoints.length} weather checkpoints</h3>
      <small>ETAs in {Intl.DateTimeFormat().resolvedOptions().timeZone}</small>
    </div>
    <div className="legend">{Object.entries(risks).map(([level,color])=>
      <span key={level}><i style={{background:color}}/>{level}</span>)}</div>
    {route.noTravel && <p role="alert" className="problem">No Travel conditions on this route. Review the flagged checkpoints.</p>}
    {route.incomplete && <p className="problem">Incomplete forecast. Unknown checkpoints cannot be assessed.</p>}
    <div className="stopList">
      {route.checkpoints.map((cp,i)=>
        <button key={i} onClick={()=>focus.current?.(i)}>
          <span>{title(cp,i,route.checkpoints.length)}<small>{arrival(cp)}</small></span>
          <span>{conditions(cp).join(' · ')}</span>
          <span style={{color:risks[cp.risk]}}>{cp.risk}<small>{cp.reasons.join(', ')}</small></span>
        </button>)}
    </div>
    <small>Forecast by <a href="https://open-meteo.com/">Open-Meteo</a> · Hourly precipitation estimates · Select a checkpoint to locate it.</small>
  </section>
}
