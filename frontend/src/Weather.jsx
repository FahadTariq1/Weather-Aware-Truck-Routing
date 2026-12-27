import React from 'react'

export function Landscape() {
  return <svg className="scene" viewBox="0 0 360 186" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    <defs>
      <linearGradient id="cloudFill" x2="0" y2="1"><stop stopColor="#fff"/><stop offset="1" stopColor="#a8c7e5"/></linearGradient>
      <linearGradient id="sky" x2=".25" y2="1"><stop stopColor="#235fac"/><stop offset=".6" stopColor="#73c6ef"/><stop offset=".85" stopColor="#ffd6a3"/></linearGradient>
      <linearGradient id="shade"><stop stopColor="#0b274e" stopOpacity=".82"/><stop offset="1" stopColor="#0b274e" stopOpacity="0"/></linearGradient>
      <radialGradient id="sunlight"><stop stopColor="#ffffde"/><stop offset="1" stopColor="#fff2c4" stopOpacity="0"/></radialGradient>
    </defs>
    <path fill="url(#sky)" d="M0 0H360V186H0Z"/>
    <circle cx="286" cy="64" r="80" fill="url(#sunlight)"/>
    <circle cx="286" cy="64" r="26" fill="#ffefba"/>
    <path className="drift" fill="#fff" opacity=".83" d="M170 78q4-12 23-10 9-26 34-13 18-4 24 12 27-2 35 11ZM260 97q8-14 31-11 14-32 40-16 20-4 26 12 18 1 21 15Z"/>
    <path fill="#5f91b1" d="M0 132L85 88 118 110 165 93 215 122 271 98 295 107 360 76V186H0Z"/>
    <path fill="#2f6486" d="M0 108L100 120 180 108 237 137 312 113 360 94V186H0Z"/>
    <path fill="#123a50" d="M0 117Q70 103 213 145L360 114V186H0Z"/>
    {Array.from({length:44},(_,i)=><path key={i} transform={'translate('+i*9+' '+(149-Math.abs(i*9-213)*.18)+') scale('+(0.3+i%5*.14)+')'} fill="#123a50" d="M-9 0L-3-12H-6L0-31 7-12H4L10 0Z"/>)}
    <path fill="#293947" d="M213 143H230L360 186H85Z"/>
    <path className="roadMarks" stroke="#ffeab1" strokeWidth="2" strokeDasharray="6 5" d="M222 144L204 186"/>
    <path fill="url(#shade)" d="M0 0H285V186H0Z"/>
    <g className="truckRide">
      <path fill="#fafafa" d="M0 7L34 0H62V34H34L0 21Z"/>
      <path fill="#98aec1" d="M0 7L34 0V34L0 21Z"/>
      <path fill="#38455b" d="M36 2H60V32H36Z"/>
      <path fill="#d1dae4" d="M38 4H47V28H38ZM49 4H58V28H49Z"/>
      <path stroke="#131f30" strokeWidth="6" d="M35 36H64"/>
      <path stroke="#ff6946" strokeWidth="3" d="M36 33H42M55 33H61"/>
    </g>
  </svg>
}
