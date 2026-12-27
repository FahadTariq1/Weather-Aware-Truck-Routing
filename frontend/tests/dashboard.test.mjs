import {test} from 'node:test'
import assert from 'node:assert/strict'
import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {build} from 'vite'

await build({
  logLevel:'error',
  build:{
    ssr:true,
    outDir:'node_modules/.dashboard-tests',
    rolldownOptions:{input:['src/TruckRoutes.jsx','src/Locations.jsx','src/RouteWeather.jsx']}
  }
})
const {TruckRoutes,createTripSearch}=await import('../node_modules/.dashboard-tests/TruckRoutes.js')
const {Address}=await import('../node_modules/.dashboard-tests/Locations.js')

function route(rank, level){
  const arrival='2030-02-01T10:15:00-06:00'
  return {rank,arrival,seconds:4500,miles:50,warnings:[],
    riskMiles:{High:0,Severe:0},averageRisk:level==='Unknown'?null:1,
    incomplete:level==='Unknown',noTravel:level==='No Travel',
    checkpoints:[0,25,50].map(miles=>({
      miles,eta:arrival,risk:level,reasons:[],weather:{wind:15}
    }))}
}

function render(routes,recommended){
  const state={routes,recommended,reason:'test reason',done:true,
    gridId:'abc',settings:{interval:25,load:35000}}
  return renderToStaticMarkup(React.createElement(TruckRoutes,{state,places:[]}))
}

test('recommended alternative is selected, even when not first',()=>{
  const html=render([route(null,'Unknown'),route(1,'Low'),route(2,'Moderate')],1)
  assert.match(html,/Route B recommended/)
  assert.match(html,/aria-pressed="true"><span class="bar"><strong>.*?Route B/)
  assert.match(html,/Weather risk heatmap/)
  assert.match(html,/UTC-06:00/)
  assert.match(html,/3 weather checkpoints/)
  assert.match(html,/Wind 15 mph/)
})

test('no winner on blocked or unavailable routes',()=>{
  const html=render([route(null,'No Travel'),route(null,'Unknown')],null)
  assert.match(html,/No route recommended/)
  assert.match(html,/No Travel conditions/)
  assert.match(html,/Incomplete forecast/)
  assert.doesNotMatch(html,/class="badge"/)
  assert.match(render([],null),/No usable truck routes/)
})

test('editing a cleared address is supported',()=>{
  const input=React.createElement(Address,{place:null,name:'origin',title:'Origin'})
  assert.match(renderToStaticMarkup(input),/value=""/)
})

test('late responses cannot overwrite a newer trip',async()=>{
  let state
  const requests=[]
  const client={post:(url,body,options)=>new Promise(resolve=>{
    requests.push({resolve,signal:options.signal})
  })}
  const search=createTripSearch(next=>{state=next},client)
  const first=search.find([{},{}],{date:'2030-01-01',time:'08:00'})
  const second=search.find([{},{}],{date:'2030-01-01',time:'09:00'})
  assert.ok(requests[0].signal.aborted)
  requests[1].resolve({data:{gridId:'new'}})
  await second
  requests[0].resolve({data:{gridId:'old'}})
  await first
  assert.equal(state.gridId,'new')
})

import {earliestDeparture,tooEarly,defaultDate} from '../src/departure.js'

test('future-only departure uses origin time and handles midnight',()=>{
  const now=Date.parse('2030-01-02T05:59:42Z')
  const chicago=earliestDeparture('America/Chicago',now)
  assert.deepEqual(chicago,{date:'2030-01-02',time:'00:00'})
  assert.equal(tooEarly({date:'2030-01-01',time:'23:59'},chicago),true)
  assert.equal(tooEarly(chicago,chicago),false)
  assert.equal(earliestDeparture('America/Los_Angeles',now).date,'2030-01-01')
  assert.match(defaultDate('America/Chicago'),/^\d{4}-\d{2}-\d{2}$/)
})

test('time limit applies only to today and expires on refresh',()=>{
  const now=Date.parse('2030-01-02T18:30:30Z')
  const zone='America/Chicago'
  const limit=earliestDeparture(zone,now)
  assert.equal(limit.time,'12:31')
  assert.ok(tooEarly({date:limit.date,time:'12:30'},limit))
  assert.ok(!tooEarly({date:'2030-01-03',time:'00:01'},limit))
  assert.ok(tooEarly(limit,earliestDeparture(zone,now+60000)))
})

import {truckPath} from '../src/truckPath.js'

test('truck follows unequal road segments and rotates through corners',()=>{
  const path=truckPath([{x:0,y:0},{x:3,y:0},{x:3,y:0},{x:3,y:7}])
  assert.deepEqual(path(0,1),{x:0,y:0,angle:0})
  assert.deepEqual(path(.3,1),{x:3,y:0,angle:Math.PI/4})
  assert.deepEqual(path(.5,1),{x:3,y:2,angle:Math.PI/2})
  assert.deepEqual(path(1,1),{x:3,y:7,angle:Math.PI/2})
  assert.equal(truckPath([{x:0,y:0},{x:0,y:0}]),null)
})

test('preview weather animations follow the selected checkpoint forecast',async()=>{
  const {RouteWeather}=await import('../node_modules/.dashboard-tests/RouteWeather.js')
  const trip=route(1,'Low')
  trip.checkpoints[0].weather={wind:22,rain:0,snow:0}
  trip.checkpoints[1].weather={wind:12,rain:.2,snow:.3}
  trip.checkpoints[2].weather={}
  const panel=index=>renderToStaticMarkup(React.createElement(RouteWeather,{route:trip,index,pinned:index===1}))
  assert.match(panel(0),/class="breeze"/)
  assert.doesNotMatch(panel(0),/rainfall|snowfall/)
  assert.match(panel(1),/Selected/)
  assert.match(panel(1),/rainfall/)
  assert.match(panel(1),/snowfall/)
  assert.doesNotMatch(panel(2),/rainfall|snowfall|class="breeze"|Calm/)
})
