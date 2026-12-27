import React, {useEffect, useMemo, useRef, useState} from 'react'
import {RouteWeather} from './RouteWeather'
import {truckPath} from './truckPath'

const zoom = 15
const duration = 25000
const truck = `<svg viewBox="0 0 54 28" width="54" height="28" aria-hidden="true">
  <defs><linearGradient id="headlight"><stop stop-color="#fff7af" stop-opacity=".95"/><stop offset="1" stop-color="#fff7af" stop-opacity="0"/></linearGradient></defs>
  <path d="M51 9L80 1V17L51 12ZM51 16L80 11V27L51 19Z" fill="url(#headlight)"/>
  <rect x="4" y="2" width="11" height="24" rx="3" fill="#101926"/>
  <rect x="35" y="2" width="12" height="24" rx="3" fill="#101926"/>
  <path fill="#142437" d="M23 8h20v12H23z"/>
  <rect x="1" y="4" width="31" height="20" rx="3" fill="#f8fafc" stroke="#142437" stroke-width="2"/>
  <path d="M6 7v14m5-14v14m5-14v14m5-14v14m5-14v14" stroke="#b2c4d7" stroke-width="2"/>
  <path d="M34 4h12l6 5v10l-6 5H34Z" fill="#bcf978" stroke="#142437" stroke-width="2"/>
  <path d="M42 6l5 3v10l-5 3Z" fill="#183552"/>
  <path d="M50 9v3m0 4v3" stroke="#fff" stroke-width="2"/>
  <path d="M2 6v4m0 8v4" stroke="#f43f5e" stroke-width="2"/>
</svg>`

export function TruckPreview({map,route,motion,name,pinned}) {
  const [paused,pause] = useState(false)
  const [finished,finish] = useState(false)
  const [run,restart] = useState(0)
  const elapsed = useRef(0)
  const [stop,setStop]=useState(0)
  const lastStop=useRef(0)
  const meter = useRef(null)

  const sample = useMemo(()=>truckPath(route.geometry.map(point=>map.project(point,zoom))),[map,route])

  useEffect(()=>{
    if (!motion || finished || !sample || !map.getPane('markerPane')) return
    const L = window.L
    const icon = L.divIcon({className:'routeTruck',html:truck,iconSize:[54,28]})
    const marker = L.marker(route.geometry[0],{
      icon, keyboard:false, interactive:false, zIndexOffset:1500
    }).addTo(map)
    const body = marker.getElement().firstElementChild
    let last, frame
    function paint(){
      const progress = elapsed.current/duration
      const stops=route.checkpoints
      const miles=progress*stops.at(-1).miles
      let index=progress===0?0:lastStop.current
      while(index+1<stops.length && miles>=(stops[index].miles+stops[index+1].miles)/2) index++
      if(index!==lastStop.current){
        lastStop.current=index
        setStop(index)
      }
      const {x,y,angle} = sample(progress, 6*map.getZoomScale(zoom,map.getZoom()))
      marker.setLatLng(map.unproject([x,y],zoom))
      body.style.transform = 'rotate('+angle+'rad)'
      meter.current.style.transform = 'scaleX('+progress+')'
    }
    function tick(now){
      if (last !== undefined) elapsed.current=Math.min(duration,elapsed.current+Math.min(100,now-last))
      last=now
      paint()
      if(elapsed.current===duration) finish(true)
      else frame=requestAnimationFrame(tick)
    }
    paint()
    if(!paused) frame=requestAnimationFrame(tick)
    return ()=>{cancelAnimationFrame(frame);marker.remove()}
  },[map,route,motion,paused,finished,run,sample])

  return <>
    <RouteWeather route={route} index={pinned ?? stop} pinned={pinned!=null}/>
    {motion && sample && <div className="truckControls">
    <span>{name} · {finished?'Preview complete':'Truck preview'}</span>
    <div className="truckMeter" aria-hidden="true"><div ref={meter} style={finished?{transform:"scaleX(1)"}:undefined}/></div>
    {!finished && <button onClick={()=>pause(!paused)}>{paused?'Resume':'Pause'}</button>}
    <button onClick={()=>{elapsed.current=0;finish(false);pause(false);restart(n=>n+1)}}>Replay</button>
    </div>}
  </>
}
