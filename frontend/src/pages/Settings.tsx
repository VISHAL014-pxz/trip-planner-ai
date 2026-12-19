import { useEffect, useState } from 'react'
import { Save, Trash2, SlidersHorizontal, KeyRound, PlugZap, CheckCircle2, AlertTriangle } from 'lucide-react'
import { PageHeading } from '../components/shared/PageHeading'
import { defaultSettings, interests, type Settings } from '../types'
import { getSettings, saveSettings, clearData } from '../services/storage'
import {
  fetchGeminiSettings,
  getSessionGeminiConfig,
  saveSessionGeminiConfig,
  testGeminiConnection,
} from '../services/api'

export function SettingsPage() {
  const [initial] = useState(() => {
    try {
      return { value: getSettings(), error: '' }
    } catch (e) {
      return { value: defaultSettings, error: (e as Error).message }
    }
  })
  const [settings, setSettings] = useState<Settings>(initial.value)
  const [notice, setNotice] = useState(initial.error)

  // Gemini API settings (matching SmartTrip AI sidebar controls)
  const [supportedModels, setSupportedModels] = useState<string[]>(['gemini-2.5-flash'])
  const [hasEnvKey, setHasEnvKey] = useState<boolean | null>(null)
  const [sessionModel, setSessionModel] = useState<string>(() => getSessionGeminiConfig().model)
  const [sessionKey, setSessionKey] = useState<string>(() => getSessionGeminiConfig().apiKey)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState<{ ok: boolean; message: string } | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetchGeminiSettings(controller.signal)
      .then(info => {
        setSupportedModels(info.supported_models)
        setHasEnvKey(info.has_env_key)
        setSessionModel(prev => prev || info.default_model)
      })
      .catch(() => {
        setHasEnvKey(null)
      })
    return () => controller.abort()
  }, [])

  function clear() {
    if (!window.confirm('Clear all TripMind drafts and settings saved in this browser? This cannot be undone.')) return
    try {
      clearData()
      setSettings(defaultSettings)
      setNotice('All TripMind local data has been cleared.')
    } catch {
      setNotice('Could not clear storage. Check browser permissions.')
    }
  }

  async function handleTestGemini() {
    setTesting(true)
    setTestResult(null)
    saveSessionGeminiConfig({ model: sessionModel, apiKey: sessionKey.trim() })
    try {
      const res = await testGeminiConnection(sessionModel, sessionKey.trim())
      if (res.available_models?.length) {
        setSupportedModels(prev => Array.from(new Set([...(res.resolved_model ? [res.resolved_model] : []), ...res.available_models, ...prev])))
      }
      if (res.ok && res.resolved_model && res.resolved_model !== sessionModel) {
        setSessionModel(res.resolved_model)
        saveSessionGeminiConfig({ model: res.resolved_model, apiKey: sessionKey.trim() })
      }
      setTestResult({ ok: res.ok, message: res.message })
    } catch (err) {
      setTestResult({ ok: false, message: (err as Error).message || 'Could not reach backend.' })
    } finally {
      setTesting(false)
    }
  }

  return (
    <div className="container page-shell settings-shell">
      <PageHeading
        eyebrow="THE PERSONAL TOUCHES"
        title="Make yourself at home."
        description="Configure your travel profile and Gemini AI model preferences."
      />

      <section className="settings-panel" style={{ marginBottom: '2rem' }}>
        <div className="settings-section">
          <div>
            <KeyRound size={21} />
            <h2>Gemini AI settings</h2>
            <p>
              {hasEnvKey === true
                ? 'API Key loaded from backend .env file.'
                : hasEnvKey === false
                  ? 'No API key found in .env. Add GEMINI_API_KEY in .env or enter a temporary session override below.'
                  : 'Connect to the backend to verify Gemini configuration.'}
            </p>
          </div>
          <div className="form-grid">
            <label>
              Gemini Model
              <select
                value={sessionModel}
                onChange={e => {
                  setSessionModel(e.target.value)
                  saveSessionGeminiConfig({ model: e.target.value, apiKey: sessionKey.trim() })
                }}
              >
                {supportedModels.map(m => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </label>
            <label>
              Session API Key Override (Optional)
              <input
                type="password"
                placeholder="Leave blank to use .env GEMINI_API_KEY"
                value={sessionKey}
                onChange={e => {
                  setSessionKey(e.target.value)
                  saveSessionGeminiConfig({ model: sessionModel, apiKey: e.target.value.trim() })
                }}
              />
            </label>
            <div className="full-span" style={{ display: 'flex', gap: '1rem', alignItems: 'center', flexWrap: 'wrap' }}>
              <button type="button" className="button button-outline" onClick={() => void handleTestGemini()} disabled={testing}>
                <PlugZap size={16} /> {testing ? 'Testing connection...' : 'Test Gemini Connection'}
              </button>
              {testResult && (
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', color: testResult.ok ? 'var(--primary)' : '#b42318', fontSize: '0.92rem' }}>
                  {testResult.ok ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
                  {testResult.message}
                </span>
              )}
            </div>
          </div>
        </div>
      </section>

      <form
        className="settings-panel"
        onSubmit={e => {
          e.preventDefault()
          try {
            saveSettings(settings)
            setNotice('Your preferences have been saved on this device.')
          } catch (error) {
            setNotice((error as Error).message)
          }
        }}
      >
        <div className="settings-section">
          <div>
            <SlidersHorizontal size={21} />
            <h2>Your travel profile</h2>
            <p>Your starting point for future adventures.</p>
          </div>
          <div className="form-grid">
            <label>
              Display name
              <input
                maxLength={80}
                value={settings.name}
                placeholder="What should we call you?"
                onChange={e => setSettings({ ...settings, name: e.target.value })}
                autoComplete="given-name"
              />
            </label>
            <label>
              Default starting location
              <input
                maxLength={100}
                placeholder="e.g. Bengaluru"
                value={settings.origin}
                onChange={e => setSettings({ ...settings, origin: e.target.value })}
              />
            </label>
            <label>
              Currency preference
              <select value={settings.currency} onChange={e => setSettings({ ...settings, currency: e.target.value as Settings['currency'] })}>
                <option value="INR">INR — Indian Rupee</option>
                <option value="USD">USD — US Dollar</option>
                <option value="EUR">EUR — Euro</option>
              </select>
            </label>
            <p className="field-help">SmartTrip AI estimates all trip budgets in INR.</p>
          </div>
        </div>

        <div className="settings-section">
          <div>
            <h2>What moves you?</h2>
            <p>Preselected interests for new trip plans.</p>
          </div>
          <fieldset>
            <legend className="sr-only">Default travel interests</legend>
            <div className="choice-row">
              {interests.map(interest => (
                <label className="choice" key={interest}>
                  <input
                    type="checkbox"
                    checked={settings.interests.includes(interest)}
                    onChange={e =>
                      setSettings({
                        ...settings,
                        interests: e.target.checked
                          ? [...settings.interests, interest]
                          : settings.interests.filter(i => i !== interest),
                      })
                    }
                  />
                  <span>{interest}</span>
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div className="settings-section">
          <div>
            <h2>A calmer experience</h2>
            <p>We also respect your device’s motion setting.</p>
          </div>
          <label className="toggle-label">
            <input
              type="checkbox"
              checked={settings.reducedMotion}
              onChange={e => setSettings({ ...settings, reducedMotion: e.target.checked })}
            />
            <span>
              <strong>Reduced motion</strong>
              <small>Minimize transitions and scroll animations.</small>
            </span>
          </label>
        </div>

        {notice && <div className="notice" role="status">{notice}</div>}
        <div className="settings-save">
          <button type="submit" className="button"><Save size={17} /> Save preferences</button>
        </div>
      </form>

      <section className="danger-zone">
        <div>
          <h3>A fresh start</h3>
          <p>Remove your saved drafts and preferences from this browser only.</p>
        </div>
        <button className="button button-danger" onClick={clear}><Trash2 size={16} /> Clear saved local data</button>
      </section>
    </div>
  )
}
