import { useState } from 'react'
import './App.css'

// Sample request from the assignment PDF — handy for the "Try sample" button.
const SAMPLE_REQUEST = `Subject: Refund request for failed payment

Hello Team,
I am Priya Sharma from Acme Corp. We made a payment of INR 42,000 on 10-May-2026 for invoice INV-9081, but the transaction failed and the amount was still deducted from our bank account.

Please process the refund as soon as possible.

Customer ID: CUST-7781
Payment Reference: PAY-44291
Contact Email: priya@acmecorp.com

Regards,
Priya`

function App() {
  const [text, setText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)

  const submit = async () => {
    if (!text.trim()) {
      setError('Please enter a request before submitting.')
      return
    }
    setError(null)
    setResult(null)
    setLoading(true)
    try {
      const res = await fetch('/api/process', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        throw new Error(data.error || `Request failed with status ${res.status}`)
      }
      setResult(data)
    } catch (e) {
      const msg = String(e?.message || e)
      if (msg.toLowerCase().includes('failed to fetch')) {
        setError('Could not reach the backend. Is the Flask server running on port 5000?')
      } else {
        setError(msg)
      }
    } finally {
      setLoading(false)
    }
  }

  const clear = () => {
    setText('')
    setError(null)
    setResult(null)
  }

  const useSample = () => {
    setText(SAMPLE_REQUEST)
    setError(null)
    setResult(null)
  }

  return (
    <div className="container">
      <header className="header">
        <h1>AI agent workflow</h1>
        <p>
          Paste a business request. Gemini classifies and extracts the details. The pipeline then
          validates completeness, scores risk, and recommends the next action.
        </p>
      </header>

      <section className="input-section">
        <div className="label">Request input</div>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste the request text here (email, support message, contract query, etc.)..."
          rows={10}
          disabled={loading}
        />
        <div className="buttons">
          <button className="btn-primary" onClick={submit} disabled={loading}>
            {loading ? 'Processing…' : 'Run workflow'}
          </button>
          <button className="btn-secondary" onClick={useSample} disabled={loading}>
            Try sample
          </button>
          <button className="btn-secondary" onClick={clear} disabled={loading}>
            Clear
          </button>
        </div>
      </section>

      {error && (
        <div className="error-banner">
          <strong>Error:</strong> {error}
        </div>
      )}

      {loading && (
        <div className="loading-banner">
          <span className="spinner" /> Running 6-step workflow…
        </div>
      )}

      {result && <ResultPanel result={result} />}
    </div>
  )
}

/* ────────────────────────────────────────────────────────────
 * Result panel — composed of six small section components
 * ──────────────────────────────────────────────────────────── */

function ResultPanel({ result }) {
  return (
    <>
      <div className="divider"><span>Workflow result</span></div>
      <RequestTypeCard data={result.request_type} />
      <ExtractedInfoCard data={result.extracted_info} />
      <ValidationCard data={result.validation} />
      <RiskCard data={result.risk} />
      <RecommendationCard data={result.recommendation} />
      <TraceCard data={result.trace} />
    </>
  )
}

function Section({ number, title, children }) {
  return (
    <section className="result-section">
      <div className="label">{number} · {title}</div>
      <div className="card">{children}</div>
    </section>
  )
}

function RequestTypeCard({ data }) {
  return (
    <Section number="1" title="Request type">
      <div className="badge-row">
        <span className="badge badge-info">{data.category}</span>
        <span className="muted">Confidence: {data.confidence}</span>
      </div>
      {data.reasoning && <p className="reasoning">{data.reasoning}</p>}
    </Section>
  )
}

function ExtractedInfoCard({ data }) {
  const entries = Object.entries(data || {}).filter(
    ([, v]) => v !== null && v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0)
  )
  return (
    <Section number="2" title="Extracted information">
      {entries.length === 0 ? (
        <p className="muted">No fields were extracted from the request.</p>
      ) : (
        <dl className="kv-list">
          {entries.map(([key, val]) => (
            <div className="kv-row" key={key}>
              <dt>{formatKey(key)}</dt>
              <dd>{formatValue(val)}</dd>
            </div>
          ))}
        </dl>
      )}
    </Section>
  )
}

function ValidationCard({ data }) {
  const ok = data.is_complete
  return (
    <Section number="3" title="Validation">
      <div className="badge-row">
        <span className={`badge ${ok ? 'badge-success' : 'badge-danger'}`}>
          {ok ? '✓ Complete' : '✗ Incomplete'}
        </span>
        <span className="muted">
          {ok
            ? 'All required fields present'
            : `Missing ${data.missing_fields.length} required field${data.missing_fields.length === 1 ? '' : 's'}`}
        </span>
      </div>
      {!ok && data.missing_fields?.length > 0 && (
        <div className="sub-block">
          <div className="sub-label">Missing fields</div>
          <ul>{data.missing_fields.map((f) => <li key={f}>{formatKey(f)}</li>)}</ul>
        </div>
      )}
      {data.warnings?.length > 0 && (
        <div className="sub-block">
          <div className="sub-label">Warnings</div>
          <ul>{data.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
        </div>
      )}
    </Section>
  )
}

function RiskCard({ data }) {
  const cls =
    data.priority === 'high'   ? 'badge-danger'  :
    data.priority === 'medium' ? 'badge-warning' : 'badge-success'
  return (
    <Section number="4" title="Risk and priority">
      <div className="badge-row spread">
        <span className={`badge ${cls}`}>{data.priority.toUpperCase()} priority</span>
        <span className="muted">
          Risk score: <span className="score">{data.risk_score} / {data.max_score}</span>
        </span>
      </div>
      {data.factors?.length > 0 && (
        <div className="sub-block">
          <div className="sub-label">Contributing factors</div>
          <ul>{data.factors.map((f, i) => <li key={i}>{f}</li>)}</ul>
        </div>
      )}
    </Section>
  )
}

function RecommendationCard({ data }) {
  return (
    <Section number="5" title="Recommended next action">
      <p className="action-text">{data.action}</p>
      <div className="meta-row">
        <span>👥 {data.assigned_to}</span>
        <span>⏱ SLA: {data.sla_hours}h</span>
        <span>⚠ Priority: {data.priority}</span>
      </div>
    </Section>
  )
}

function TraceCard({ data }) {
  return (
    <Section number="6" title="Workflow trace">
      <ul className="trace-list">
        {data.map((step, i) => (
          <li key={i} className={`trace-row trace-${step.status}`}>
            <span className="trace-icon">{step.status === 'ok' ? '✓' : '✗'}</span>
            <span className="trace-name">{step.step}</span>
            <span className="trace-duration">{step.duration_ms} ms</span>
          </li>
        ))}
      </ul>
    </Section>
  )
}

/* helpers */

function formatKey(key) {
  return String(key).replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())
}

function formatValue(val) {
  if (Array.isArray(val)) return val.join(', ')
  if (typeof val === 'object' && val !== null) return JSON.stringify(val)
  return String(val)
}

export default App
