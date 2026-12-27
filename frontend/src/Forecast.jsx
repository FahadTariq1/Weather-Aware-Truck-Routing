import React, {useEffect, useState, useRef} from 'react'
import {api} from './api'
import {risks,arrival} from './Checkpoints'

const palette=Object.values(risks)

export function Forecast({id,map}){
  const cells=useRef([])
  const [visible,toggle]=useState(true)
  const [hour,seek]=useState(0)
  const [playing,play]=useState(false)
  const [grid,setGrid]=useState(null)
  const [error,setError]=useState('')
  const [attempt,retry]=useState(0)

  useEffect(()=>{
    if(!visible || grid) return
    const controller=new AbortController()
    setError('')
    api.get('/api/weather-grid/',{params:{id},timeout:25000,signal:controller.signal})
      .then(({data})=>{if(!controller.signal.aborted) setGrid(data)})
      .catch(e=>{
        if(!controller.signal.aborted) setError(e.response?.data?.detail || 'Weather grid unavailable.')
      })
    return ()=>controller.abort()
  },[id,grid,visible,attempt])

  useEffect(()=>{
    if(!playing) return
    if(hour===48){play(false);return}
    const timer=setTimeout(()=>seek(hour+1),850)
    return ()=>clearTimeout(timer)
  },[playing,hour])

  useEffect(()=>{
    if(!visible || !grid || !map) return
    const L=window.L
    const [height,width]=grid.size
    const layer=L.layerGroup().addTo(map)
    cells.current=grid.points.map(([lat,lng])=>{
      return L.rectangle([[lat-height/2,lng-width/2],[lat+height/2,lng+width/2]],{
        pane:'forecast',className:'forecastTile',interactive:false,stroke:false,fill:true,
        fillOpacity:0
      }).addTo(layer)
    })
    return ()=>{cells.current=[];layer.remove()}
  },[grid,map,visible])

  useEffect(()=>{
    cells.current.forEach((cell,i)=>{
      const value=grid.scores[i][hour]
      cell.setStyle({fillOpacity:value===1 ? .30 : .55,fillColor:value?palette[value-1]:risks.Unknown})
    })
  },[grid,map,visible,hour])

  function jump(h){play(false);seek(h)}
  const missing=grid?.scores.filter(row=>row[hour]===null).length
  return <section className="forecast">
    <div className="bar">
      <label><input type="checkbox" checked={visible} onChange={()=>{toggle(!visible);play(false)}}/> Weather risk heatmap</label>
      {visible && grid && <output>+{hour}h · {arrival({eta:grid.hours[hour]})}</output>}
    </div>
    {visible && !grid && !error && <p role="status">Loading 48-hour forecast…</p>}
    {visible && grid && <>
      <div className="player">
        <button aria-label={playing?'Pause heatmap':'Play heatmap'} onClick={()=>{if(hour===48)seek(0);play(!playing)}}>{playing?'Ⅱ':'▶'}</button>
        <div>
          <input aria-label="Forecast hours after departure" type="range" min="0" max="48" value={hour} onChange={e=>jump(+e.target.value)}/>
          <div className="bar">{[0,12,24,36,48].map(h=><button key={h} onClick={()=>jump(h)}>{h}h</button>)}</div>
        </div>
      </div>
      <div className="legend">{Object.entries(risks).map(([level,color])=>
        <span key={level}><i style={{background:color}}/>{level}</span>)}</div>
      <p>Approx. {grid.spacing} mi grid · Map shading follows the slider. Checkpoint colors and route rankings use arrival times.</p>
      {missing>0 && <p className="problem">{missing===grid.points.length?'Forecast unavailable for this hour.':missing+' grid cells lack forecasts.'}</p>}
    </>}
    {visible && (error || (grid && missing===grid.points.length)) &&
      <p role="status">{error} <button onClick={()=>{play(false);setGrid(null);retry(attempt+1)}}>Retry forecast</button></p>}
  </section>
}
