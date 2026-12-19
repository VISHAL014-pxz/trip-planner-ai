import { useEffect, useState } from 'react'
import { defaultSettings } from '../types'
import { getSettings } from '../services/storage'
export function useSettings() {
  const read = () => { try { return getSettings() } catch { return defaultSettings } }
  const [settings, setSettings] = useState(read)
  useEffect(() => {
    const update = () => setSettings(read())
    window.addEventListener('tripmind:settings', update)
    window.addEventListener('storage', update)
    return () => { window.removeEventListener('tripmind:settings', update); window.removeEventListener('storage', update) }
  }, [])
  return settings
}
