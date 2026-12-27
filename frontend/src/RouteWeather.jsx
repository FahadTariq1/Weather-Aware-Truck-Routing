import React from 'react'
import {arrival, conditions, risks, title} from './Checkpoints'

export function RouteWeather({route,index,pinned}){
  const cp=route.checkpoints[index]
  const {wind,rain,snow}=cp.weather
  const wet=rain>0 || snow>0
  const speed=Math.max(.75, 4 - (wind || 0)/15)
  return <section className="routeWeather" style={{'--risk':risks[cp.risk],'--breeze':speed+'s'}}>
    <svg viewBox="0 0 140 82" aria-hidden="true">
      {wind>0 && <g className="breeze" stroke="#9ad9ff" strokeWidth="2" fill="none" strokeLinecap="round">
        <path d="M2 24H89q14 0 10-9t-12 0"/>
        <path d="M-10 35H115q18 0 10-12"/>
        <path d="M9 46H86q13 0 9 9t-13-1"/>
      </g>}
      {wet && <g className="rainCloud">
        <path d="M43 41a13 13 0 1 1 0-26 21 21 0 0 1 39 0 14 14 0 1 1 3 26Z" fill="#9bbada"/>
        <path d="M55 46a10 10 0 1 1 2-20 16 16 0 0 1 31-3 12 12 0 1 1 6 23Z" fill="#d8ebff"/>
      </g>}
      {rain>0 && Array.from({length:9},(_,i)=>
        <path key={i} className="rainfall" style={{animationDelay:-i*.26+'s'}}
          d={'M'+(47+i*7)+' 46l-4 10'} stroke="#65cdff" strokeWidth="2" strokeLinecap="round"/>)}
      {snow>0 && Array.from({length:12},(_,i)=>
        <circle className="snowfall" key={i} cx={45+i*5} cy="44" r={1+i%3*.55}
          style={{animationDelay:-i*.39+'s'}} fill="white"/>)}
      {!wet && !wind && <text x="65" y="50" fontSize="23" textAnchor="middle" fill="#cfe4f7">{wind===0?'Calm':'—'}</text>}
    </svg>
    <div key={index} className="reading">
      <strong>{pinned?'Selected':'Preview'} · {title(cp,index,route.checkpoints.length)}</strong>
      <small>ETA {arrival(cp)}</small>
      <div>{conditions(cp).join(' · ')}</div>
    </div>
    <b>{cp.risk}{cp.risk==='No Travel'?'':' risk'}</b>
  </section>
}
