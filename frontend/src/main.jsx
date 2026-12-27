import { Address, defaults } from './Locations'
import React, { useState, useRef, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { defaultDate, earliestDeparture, tooEarly } from './departure'
import { Landscape } from './Weather'
import { TruckRoutes, useTruckRoutes } from './TruckRoutes'
import Health from './Health'
import './style.css'

function TripForm({ onPlan, places, saved }) {
  const [origin, setOrigin] = useState(places[0])
  const [destination, setDestination] = useState(places[1])
  const [message, setMessage] = useState('')
  const [date,setDate]=useState(saved.date)
  const [time,setTime]=useState(saved.time)
  const [now,setNow]=useState(Date.now)
  useEffect(()=>{
    const tick=()=>setNow(Date.now())
    const timer=setInterval(tick,10000)
    window.addEventListener('focus',tick)
    return ()=>{clearInterval(timer);window.removeEventListener('focus',tick)}
  },[])
  const zone=origin?.timeZone
  const limit=earliestDeparture(zone,now)
  const past=tooEarly({date,time},limit)
  function submit(event) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    if (!origin || !destination) {
      setMessage('Select both locations from the suggestions.')
      return
    }
    if (origin.lat === destination.lat && origin.lng === destination.lng) {
      setMessage('Choose two different locations.')
      return
    }
    if(tooEarly({date,time},earliestDeparture(zone))){
      setNow(Date.now())
      return
    }
    onPlan(data,[origin,destination])
    setMessage('')
  }
  return <form className="panel" onSubmit={submit} onChange={() => setMessage('')}>
    <div className="bar"><h2>Plan your trip</h2><button type="button" aria-label="Close" onClick={e=>e.target.closest('dialog').close()}>✕</button></div>
    <p>Search US locations and choose a suggestion for each endpoint.</p>
    <Address name="origin" title="Origin" place={origin} choose={setOrigin}/>
    <Address name="destination" title="Destination" place={destination} choose={setDestination}/>
    <div className="pair">
      <label>Departure date<input required type="date" name="date" min={limit?.date} value={date} onChange={e=>setDate(e.target.value)} /></label>
      <label>Origin time<input required type="time" name="time" min={date===limit?.date?limit.time:undefined} value={time} onChange={e=>setTime(e.target.value)} /></label>
    </div>
    {limit && <p role="status" className={past?'invalid':''}>
      {past?'Choose a future departure. ':''}Earliest departure in {zone.replaceAll('_',' ')} is {limit.date} at {limit.time}.
    </p>}
    <label>Load weight (lb)<input required type="number" name="load" min="0" step="any" defaultValue={saved.load} /></label>
    <fieldset><legend>Checkpoint interval</legend>
      <div className="options">{[10,25,50].map(mi =>
        <label key={mi}><input type="radio" name="interval" value={mi} defaultChecked={mi === +saved.interval}/><span>{mi} mi</span></label>
      )}</div>
    </fieldset>
    <button className="primary" disabled={past}>Find routes <span aria-hidden="true">→</span></button>
    <small role="status">{message}</small>
  </form>
}


function App() {
  const [routing,findRoutes]=useTruckRoutes()
  const dialog = useRef(null)
  const [motion,animate] = useState(()=>!window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [places,setPlaces]=useState(defaults)
  const [saved,setSaved]=useState(()=>({date:defaultDate(defaults[0].timeZone),time:'08:00',load:32000,interval:25}))
  const [edit,setEdit]=useState(0)
  function openEditor(){
    setEdit(n=>n+1)
    dialog.current.showModal()
  }
  function refresh(){
    if(tooEarly(saved,earliestDeparture(places[0].timeZone))) openEditor()
    else findRoutes(places,saved)
  }
  function planTrip(data,endpoints){
    const settings=Object.fromEntries(data)
    findRoutes(endpoints,settings)
    setSaved(settings)
    setPlaces(endpoints)
    dialog.current.close()
  }
  return <div className={motion?'':'still'}>
    <header><div className="wrap bar">
      <h1><svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
        <rect width="40" height="40" rx="13" fill="#bbf674"/>
        <path d="M7 29L17 11H23L33 29H24L20 18L16 29Z" fill="#12232f"/>
        <path d="M20 23V26M20 28V31" stroke="#12232f" strokeWidth="1.6"/>
      </svg>RouteCast</h1>
      <div className="tools"><Health/><button className="ghost" aria-pressed={motion} onClick={()=>animate(!motion)}>Motion {motion?'on':'off'}</button></div>
    </div></header>
    <main className="wrap">
      <div className="bar heading">
        <div className="tripText"><div className="eyebrow">TRIP OVERVIEW</div>
          <h2>{places[0].label} <em>&rarr;</em> {places[1].label}</h2>
          <p>Departing {saved.date} at {saved.time} &middot; {places[0].timeZone?.replaceAll('_',' ') || 'Origin time'}</p>
        </div>
        <Landscape/>
        <button className="primary" onClick={openEditor}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 16L17 3L21 7L8 20H4ZM14 6L18 10"/></svg>Edit trip
        </button>
      </div>
      <dialog ref={dialog}><TripForm saved={saved} key={edit} places={places} onPlan={planTrip}/></dialog>
      <TruckRoutes motion={motion} key={routing.gridId || JSON.stringify(saved)} places={places} state={routing} search={refresh}/>
    </main>
  </div>
}

createRoot(document.getElementById('root')).render(<App />)
