import React, { useEffect, useState } from 'react'

import { api } from './api'

export default function Health() {
  const [status, setStatus] = useState('Checking connection…')

  async function checkConnection() {
    setStatus('Checking connection…')
    try {
      const { data } = await api.get('/api/health/')
      setStatus(data.status === 'ok' ? 'Backend connected' : 'Unexpected response')
    } catch {
      setStatus('Backend unavailable')
    }
  }

  useEffect(() => { checkConnection() }, [])

  return <button className="health" title="Check again" onClick={checkConnection}><span role="status">{status}</span> ↻</button>
}
