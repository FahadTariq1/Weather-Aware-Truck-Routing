import {Checkpoints,risks} from './Checkpoints'
import React, {useEffect, useRef, useState} from 'react'
import {api} from './api'
import {LocationMap} from './Locations'

export const colors=['#168650','#2454d5','#9d36c1']
const names=['Route A','Route B','Route C']

export function createTripSearch(set, client=api){
  let pending
  async function find([origin,destination],settings){
    pending?.abort()
    const controller=new AbortController()
    pending=controller
    set({routes:[],loading:true})
    try {
      const {data}=await client.post('/api/trip-analysis/',{
        origin,destination,load:Number(settings.load),interval:Number(settings.interval),
        departure:settings.date+'T'+settings.time
      },{signal:controller.signal,timeout:75000})
      if(!controller.signal.aborted) set({...data,done:true,settings})
    } catch(error){
      if(!controller.signal.aborted) set({routes:[],error:error.response?.data?.detail || 'Routing unavailable. Check the Django connection.'})
    }
  }
  return {find,cancel:()=>pending?.abort()}
}

export function useTruckRoutes(){
  const [state,set]=useState({routes:[]})
  const [search]=useState(()=>createTripSearch(set))
  useEffect(()=>search.cancel,[search])
  return [state,search.find]
}

function duration(seconds){
  const minutes=Math.ceil(seconds/60)
  return Math.floor(minutes/60)+'h '+minutes%60+'m'
}

function eta(iso){
  const local=iso.slice(0,16)
  return new Date(local+'Z').toLocaleString([],{
    timeZone:'UTC',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'
  })+' UTC'+iso.slice(19)
}

export function TruckRoutes({places,state,search,motion}){
  const focus=useRef(null)
  const [index,select]=useState(null)
  const {routes,loading,error,done,excluded}=state
  const current=routes[index]?index:(state.recommended ?? 0)
  return <section className="panel locations">
    <div className="bar"><h3>Truck routes</h3>
      <button className="primary" disabled={loading} onClick={()=>{select(null);search()}}>
        {loading?'Checking routes and weather…':done?'Refresh routes':'Find routes'}
      </button>
    </div>
    <p>Standard truck profile · Vehicle dimensions and gross weight unspecified. Weather risk uses the entered cargo weight.</p>
    {done && <p>{Number(state.settings.load).toLocaleString()} lb cargo / {state.settings.interval} mi checkpoint spacing</p>}
    {loading && <div className="searchTrack" role="progressbar" aria-label="Calculating route forecasts"/>}
    <div role="status">
      {error && <p className="problem">{error}</p>}
      {done && routes.length<3 && <p>{routes.length===0?'No usable truck routes found. Try different locations.':
        'Showing '+routes.length+' of 3 requested routes. No other distinct usable alternatives were available.'}</p>}
      {excluded>0 && <p className="problem">Excluded {excluded} due to critical HERE notices.</p>}
    </div>
    {done && routes.length>0 && <div className="verdict" role="status">
      <strong>{state.recommended==null?'No route recommended':names[state.recommended]+' recommended'}</strong>
      <p>{state.reason}</p>
      {state.recommended!=null && routes[state.recommended].riskMiles.Severe>0 &&
        <p className="problem">Even the top route includes severe conditions. Consider a later departure.</p>}
      <small>Ranked by severe miles, high miles, average risk, then time. Routes with missing forecasts or No Travel conditions are excluded.</small>
    </div>}
    <div className="choices">{routes.map((route,i)=>
      <button className="card" key={i} style={{'--route':colors[i]}} onClick={()=>select(i)} aria-pressed={i===current}>
        <span className="bar"><strong><i/>{names[i]}</strong>
          {route.rank===1?<b className="badge">Recommended</b>:route.rank?<small>Rank {route.rank}</small>:<small className="problem">Excluded</small>}
        </span>
        <span className="duration">{duration(route.seconds)} <small>· {route.miles} mi</small></span>
        <small>ETA {eta(route.arrival)}</small>
        <span>{route.riskMiles.Severe} severe mi / {route.riskMiles.High} high mi</span>
        <small>Average risk {route.averageRisk==null?'unavailable':route.averageRisk.toFixed(2)+' / 5'}</small>
        <span>{route.checkpoints.length} checkpoints</span>
        <span className="riskRibbon" aria-hidden="true">
          {Object.entries(risks).map(([level,color])=>route.riskMiles[level]>0 &&
            <span key={level} style={{flex:route.riskMiles[level],background:color}}/>)}
        </span>
        <span className="riskCounts">{Object.entries(risks).map(([level,color])=>{
          const count=route.checkpoints.filter(cp=>cp.risk===level).length
          return count ? <small key={level} style={{color}}>{count} {level}</small> : null
        })}</span>
        {route.noTravel && <small className="problem">No Travel on this route</small>}
        {route.incomplete && <small className="problem">Incomplete forecast</small>}
        {route.warnings.map((warning,j)=><small key={j} className="problem">{warning}</small>)}
      </button>
    )}</div>
    <LocationMap motion={motion} gridId={state.gridId} focus={focus} places={places} routes={routes} colors={colors} selected={current} select={select}/>
    {routes[current] && <Checkpoints route={routes[current]} focus={focus}/>}
    {done && <small>Routing © HERE · Arrival times are local to the destination.</small>}
  </section>
}
