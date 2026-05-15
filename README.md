# AI Agent Workflow Application

A small full-stack application that takes a free-form business request (a refund email, a support ticket, a contract query, etc.) and runs it through a 6-step AI-assisted workflow to classify it, extract key fields, validate completeness, score risk, and recommend the next action.

Built as part of a coding test. Backend is Flask, frontend is React + Vite, LLM is Google Gemini 2.5 Flash.

---

## How it works

```
User pastes request
        │
        ▼
┌───────────────────────────┐
│  1. Classify         (LLM) │  → category, confidence, reasoning
├───────────────────────────┤
│  2. Extract info     (LLM) │  → structured JSON of relevant fields
├───────────────────────────┤
│  3. Validate         (rule)│  → checks required fields per category
├───────────────────────────┤
│  4. Assess risk      (rule)│  → priority + risk score + factors
├───────────────────────────┤
│  5. Recommend action (rule)│  → assigned team, SLA, next action
├───────────────────────────┤
│  6. Trace (orchestrator)   │  → per-step status + duration
└───────────────────────────┘
        │
        ▼
   JSON result → 6 result cards in the UI
```

The two LLM steps use Gemini's native JSON mode (`response_mime_type: "application/json"`), so the wrapper does not have to parse around markdown fences.

---

## Tech stack

| Layer    | Choice                 | Why                                                |
|----------|------------------------|----------------------------------------------------|
| Backend  | Flask 3 + flask-cors   | Minimal, fast to read, exactly what's needed       |
| LLM      | Gemini 2.5 Flash       | Fast, cheap, generous free tier, native JSON mode  |
| Frontend | React 18 + Vite        | Standard, hot reload, dev proxy avoids CORS pain   |
| Styling  | Plain CSS              | No framework needed for a minimal functional UI    |

---

## Project structure

```
ai-agent-workflow/
├── README.md
├── .gitignore
├── backend/
│   ├── app.py              # Flask app — 2 endpoints
│   ├── workflow.py         # The 6-step pipeline
│   ├── llm_client.py       # Gemini wrapper with JSON mode
│   ├── requirements.txt
│   └── .env.example        # Template — copy to .env and add your key
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js      # /api proxy → Flask:5000
    └── src/
        ├── main.jsx
        ├── App.jsx         # Main component + 6 result sub-components
        ├── App.css
        └── index.css
```

---

## Setup

### Prerequisites

- Python 3.9 or newer
- Node.js 18 or newer
- A free Gemini API key — get one at https://aistudio.google.com/apikey

### Backend

```bash
cd backend

# 1. Create a virtual environment
python -m venv venv
source venv/bin/activate         # macOS / Linux
# venv\Scripts\activate           # Windows PowerShell

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Set up your API key
cp .env.example .env             # macOS / Linux
# copy .env.example .env          # Windows
# Now open .env and replace `your_gemini_api_key_here` with your real key.

# 4. Run the Flask server
python app.py
```

The backend starts on `http://localhost:5000`.
Sanity check: `curl http://localhost:5000/api/health` should return `{"status":"ok","model":"gemini-2.5-flash"}`.

### Frontend

In a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

The frontend starts on `http://localhost:5173`. Open it in a browser.

Vite proxies `/api/*` to `http://localhost:5000`, so no CORS configuration is needed during development.

---

## Usage

1. Open `http://localhost:5173`.
2. Paste a business request into the textarea — or click **Try sample** to load the assignment's refund example.
3. Click **Run workflow**.
4. After ~1–2 seconds, six result cards appear:
   - **Request type** — category, confidence, model reasoning
   - **Extracted information** — structured key-value pairs
   - **Validation** — completeness check vs required fields for that category
   - **Risk and priority** — score, priority bucket, contributing factors
   - **Recommended next action** — assigned team, SLA, the action itself
   - **Workflow trace** — each step with status and duration

---

## API reference

### `GET /api/health`

Quick liveness check.

```json
{ "status": "ok", "model": "gemini-2.5-flash" }
```

### `POST /api/process`

Run a request through the full workflow.

Request:
```json
{ "text": "Subject: Refund request for failed payment ..." }
```

Response (truncated):
```json
{
  "request_type": {
    "category": "refund_request",
    "confidence": "high",
    "reasoning": "The message explicitly asks for a refund..."
  },
  "extracted_info": {
    "customer_name": "Priya Sharma",
    "amount": 42000,
    "currency": "INR",
    "invoice_id": "INV-9081",
    "contact_email": "priya@acmecorp.com",
    ...
  },
  "validation": {
    "is_complete": true,
    "required_fields": ["customer_name", "amount", "invoice_id", "contact_email"],
    "missing_fields": [],
    "warnings": []
  },
  "risk": {
    "priority": "high",
    "risk_score": 5,
    "max_score": 9,
    "factors": ["High monetary value involved (42000).", "Category 'refund_request' is inherently sensitive."]
  },
  "recommendation": {
    "action": "Escalate to Finance Team for immediate handling",
    "assigned_to": "Finance Team",
    "priority": "high",
    "sla_hours": 4
  },
  "trace": [
    { "step": "classify",    "status": "ok", "duration_ms": 412, "output": { ... } },
    { "step": "extract",     "status": "ok", "duration_ms": 687, "output": { ... } },
    { "step": "validate",    "status": "ok", "duration_ms": 2,   "output": { ... } },
    { "step": "assess_risk", "status": "ok", "duration_ms": 1,   "output": { ... } },
    { "step": "recommend",   "status": "ok", "duration_ms": 1,   "output": { ... } }
  ]
}
```

Error responses follow `{ "error": "...", "details": "..." }` with appropriate HTTP status codes (400 invalid input, 500 server error, 502 LLM parse error).

---

## Workflow details

### Supported categories

`refund_request`, `support_issue`, `contract_review`, `invoice_query`, `general_inquiry`, `other`.
Unknown categories from the LLM get snapped to `other` defensively.

### Required fields per category

| Category          | Required fields                                          |
|-------------------|----------------------------------------------------------|
| `refund_request`  | customer_name, amount, invoice_id, contact_email         |
| `support_issue`   | customer_name, issue_description, contact_email          |
| `contract_review` | customer_name, company, contact_email                    |
| `invoice_query`   | customer_name, invoice_id, contact_email                 |
| Others            | customer_name, contact_email                             |

### Risk scoring

| Signal                                              | Points |
|-----------------------------------------------------|--------|
| Urgency keyword in body (urgent, asap, critical...) | +3     |
| Monetary amount ≥ 25,000                            | +3     |
| Sensitive category (refund, contract)               | +2     |
| Incomplete information                              | +1     |

Score thresholds: `≥5` → high, `≥3` → medium, else low.
SLA: high = 4h, medium = 24h, low = 72h.

### Routing

| Category          | Routed to              |
|-------------------|------------------------|
| `refund_request`  | Finance Team           |
| `support_issue`   | Customer Support       |
| `contract_review` | Legal Team             |
| `invoice_query`   | Accounts Receivable    |
| `general_inquiry` | Customer Support       |
| `other`           | Triage Queue           |

If the request is incomplete, the recommended action is *always* "Reply to sender requesting missing details" regardless of priority.

---

## Features beyond the brief

A few extras layered on top of the minimum requirements:

- **Workflow trace** with per-step `status` and `duration_ms` so you can see where time is spent.
- **Sample request button** that auto-fills the assignment's refund example — reviewers can test in two clicks.
- **Lazy LLM client init** — importing `llm_client.py` doesn't fail without a key, only the actual call does. Makes the code easier to test.
- **Vite proxy** so the React code calls `/api/process` directly — no hardcoded URLs and no CORS workarounds.
- **Smart error UX** — the UI detects a network failure and specifically tells the user to check the Flask server, instead of a generic error.
- **Defensive JSON parsing** — Gemini's `response_mime_type: "application/json"` plus a try/except gives the clearest possible error if the LLM ever returns malformed output.
- **Category-aware validation** — refund requests need an amount; general inquiries don't.
- **Transparent risk scoring** — the `factors` list shows *why* a request was scored the way it was.

---

## Environment variables

| Variable             | Purpose                              | Default |
|----------------------|--------------------------------------|---------|
| `GEMINI_API_KEY`     | Your Gemini API key (required)       | —       |
| `FLASK_PORT`         | Backend port                         | 5000    |

Never commit `.env`. It is listed in `.gitignore`.

---

## Troubleshooting

| Symptom                                            | Fix                                                                                   |
|----------------------------------------------------|---------------------------------------------------------------------------------------|
| Frontend shows "Could not reach the backend"       | Flask isn't running, or is on a different port. Check the backend terminal.           |
| Backend: `GEMINI_API_KEY is not set`               | You didn't copy `.env.example` → `.env`, or didn't paste the key into `.env`.         |
| Backend: `Gemini did not return valid JSON`        | Rare. Usually a transient model error — retry once.                                   |
| Port 5000 already in use (often macOS AirPlay)     | Set `FLASK_PORT=5001` in `.env`, then update `vite.config.js` proxy target to `:5001`.|
| `python` not found                                 | Use `python3` instead.                                                                |

---

## License

MIT — feel free to use or adapt.