import {TruckPreview} from './TruckPreview'
import {Forecast} from './Forecast'
import {risks,arrival,conditions,title} from './Checkpoints'
import React, { useEffect, useRef, useState } from 'react'
import { api } from './api'

export const defaults = [
  {label:'Dallas, TX',timeZone:'America/Chicago',lat:32.7767,lng:-96.797},
  {label:'Houston, TX',timeZone:'America/Chicago',lat:29.7604,lng:-95.3698}
]

export function Address({name,title,place,choose}) {
  const [query,setQuery]=useState(() => place?.label ?? '')
  const [matches,setMatches]=useState([])
  const [hint,setHint]=useState('')
  const [active,setActive]=useState(-1)
  const [retry,setRetry]=useState(0)
  const [failed,setFailed]=useState(false)
  useEffect(()=>{
    if(place || query.trim().length<3) return
    const controller=new AbortController()
    const timer=setTimeout(async()=>{
      try {
        const {data}=await api.get('/api/geocode/',{
          params:{q:query.trim()},signal:controller.signal
        })
        if(controller.signal.aborted) return
        setMatches(data.results)
        const info=data.source==='demo'?'Demo cities only. Try Austin or Springfield.':'HERE · US addresses'
        setHint(data.results.length?info:'No matches. '+info)
      } catch(error) {
        if(controller.signal.aborted) return
        setFailed(true)
        setHint(error.response?.data?.detail || 'Search unavailable. Check Django.')
      }
    },350)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[query,place,retry])
  function update(value,result=null){
    setQuery(value);choose(result);setMatches([]);setActive(-1);setFailed(false)
    setHint(result?'':value.trim().length<3?'Enter at least 3 characters.':'Searching…')
  }
  function select(item){update(item.label,item)}
  function keydown(e){
    if(!matches.length) return
    if(e.key==='Escape'){e.preventDefault();setMatches([]);setActive(-1);setHint('Edit the search to see results.')}
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      e.preventDefault()
      setActive((active+(e.key==='ArrowDown'?1:-1)+matches.length)%matches.length)
    }
    if(e.key==='Enter' && active>=0){e.preventDefault();select(matches[active])}
  }
  return <div>
    <label>{title}<input required name={name} value={query} autoComplete="off" maxLength={200}
      role="combobox" aria-expanded={!!matches.length} aria-controls={name+'-results'}
      aria-autocomplete="list" aria-activedescendant={active<0?undefined:name+active}
      onChange={e=>update(e.target.value)} onKeyDown={keydown}/></label>
    <p className="addressHint" role="status">{hint}</p>
    {failed && <button type="button" onClick={()=>{setFailed(false);setRetry(retry+1)}}>Retry search</button>}
    <div role="listbox" aria-label={title} id={name+'-results'} className="results">
      {matches.map((item,i)=><button type="button" key={i} role="option" id={name+i}
        aria-selected={active===i} onClick={()=>select(item)}>{item.label}</button>)}
    </div>
  </div>
}

let library
function loadLeaflet(){
  if(!library) {
    const base='https://unpkg.com/leaflet@1.9.4/dist/'
    library=Promise.all(['css','js'].map(ext=>new Promise((resolve,reject)=>{
      const node=document.createElement(ext==='css'?'link':'script')
      if(ext==='css'){node.rel='stylesheet';node.href=base+'leaflet.css'}
      else node.src=base+'leaflet.js'
      node.crossOrigin='anonymous'
      node.integrity=ext==='css'?'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=':'sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo='
      node.onload=resolve
      node.onerror=reject
      document.head.append(node)
    }))).then(()=>window.L).catch(error=>{library=null;throw error})
  }
  return library
}

export function LocationMap({places,routes,colors,selected,select,focus,gridId,motion}) {
  const [instance,setInstance]=useState(null)
  const overlays=useRef([])
  const [pinned,pin]=useState(null)
  const lines=useRef([])
  const active=useRef(selected)
  function highlight(index){
    active.current=index
    overlays.current.forEach(({group,map,markers},i)=>{
      if(i!==index) group.remove()
      else {
        group.addTo(map)
        focus.current=j=>markers[j]?.openPopup()
      }
    })
    lines.current.forEach((line,i)=>line.setStyle({
      weight:i===index?8:5,opacity:i===index?1:.68
    }))
    const line=lines.current[index]
    if(line){
      line.bringToFront()
      line.getElement().classList.remove('selectedRoute')
      requestAnimationFrame(()=>line.getElement()?.classList.add('selectedRoute'))
    }
  }
  useEffect(()=>highlight(selected),[selected])
  const container=useRef(null)
  const [message,setMessage]=useState('Loading map…')
  const [attempt,retry]=useState(0)
  useEffect(()=>{
    let map,observer,cancelled=false
    setMessage('Loading map…')
    loadLeaflet().then(L=>{
      if(cancelled) return
      map=L.map(container.current,{scrollWheelZoom:false})
      map.createPane('forecast').style.zIndex=350
      map.getPane('forecast').style.pointerEvents='none'
      setInstance(map)
      const points=places.map(p=>[p.lat,p.lng])
      const bounds=L.latLngBounds(points)
      lines.current=routes.map((route,i)=>{
        const line=L.polyline(route.geometry,{color:colors[i]}).addTo(map)
        line.bindTooltip('Route '+String.fromCharCode(65+i)+' - '+route.miles+' mi')
        line.on('click',()=>select(i))
        bounds.extend(line.getBounds())
        return line
      })
      const fit=()=>map.invalidateSize().fitBounds(bounds,{padding:[55,55],maxZoom:16,animate:false})
      fit()
      overlays.current=routes.map(route=>{
        const group=L.layerGroup()
        const markers=route.checkpoints.map((cp,j)=>{
          const label=title(cp,j,route.checkpoints.length)
          const color=risks[cp.risk]
          const endpoint=j===0?'A':j===route.checkpoints.length-1?'B':''
          const size=endpoint?30:20
          const icon=L.divIcon({className:cp.score>=4?'weatherPoint hazard':'weatherPoint',iconSize:[size,size],
            html:'<span style="background:'+color+'">'+endpoint+'</span>'})
          const marker=L.marker(cp.point,{icon,title:label+' - '+cp.risk,zIndexOffset:500})
          const body=document.createElement('div')
          body.className='weatherPopup'
          body.textContent=[label,arrival(cp),cp.risk,...cp.reasons,...conditions(cp)].join('\n')
          marker.on('popupopen',()=>{
            pin({route,index:j})
            marker.getElement()?.classList.add('selectedStop')
          })
          marker.on('popupclose',()=>{
            pin(value=>value?.route===route && value.index===j ? null : value)
            marker.getElement()?.classList.remove('selectedStop')
          })
          return marker.bindPopup(body).addTo(group)
        })
        return {group,map,markers}
      })
      highlight(active.current)
      setMessage('')
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{
        maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      }).on('tileerror',()=>{if(!cancelled)setMessage('Some map tiles could not load.')}).addTo(map)
      if(!routes.length) points.forEach((point,i)=>{
        const label=document.createElement('span')
        label.textContent=places[i].label
        const icon=L.divIcon({className:'pin pin'+i,html:i?'B':'A',iconSize:[34,34]})
        L.marker(point,{icon,title:places[i].label}).addTo(map).bindPopup(label)
      })
      observer=new ResizeObserver(fit)
      observer.observe(container.current)
    }).catch(()=>{if(!cancelled)setMessage('Unable to load Leaflet. Check your connection.')})
    return ()=>{cancelled=true;setInstance(null);lines.current=[];overlays.current=[];focus.current=null;observer?.disconnect();map?.remove()}
  },[places,attempt,routes,colors,select])
  return <>


    {gridId && <Forecast key={gridId} id={gridId} map={instance}/>}
    {message && <p role="status">{message} <button onClick={()=>retry(attempt+1)}>Reload map</button></p>}
    {instance && routes[selected] && <TruckPreview key={selected} map={instance}
      route={routes[selected]} pinned={pinned?.route===routes[selected]?pinned.index:null} name={'Route '+String.fromCharCode(65+selected)} motion={motion}/>}
    <div className="leafletHost" ref={container} aria-label="Trip locations"/>
    {places.map((p,i)=><p key={i}><strong>{i?'B · Destination':'A · Origin'}</strong> {p.label} ({p.lat.toFixed(5)}, {p.lng.toFixed(5)})</p>)}
  </>
}
