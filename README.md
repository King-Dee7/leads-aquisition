# Reach Out — AI Cold Email System

A personal web app that takes a CSV of leads, researches each one, writes a personalised cold email using the $500k Cold Email Acquisition Framework, and sends it directly from your Gmail — all from a clean browser UI.

---

## What It Does

1. **Upload** an Apollo (or any) CSV of leads
2. **Verifies** each email address for free via DNS/MX record check
3. **Researches** each lead using Tavily (live web search) to find recent news, job postings, reviews, or anything specific
4. **Generates** a personalised icebreaker line using an LLM
5. **Composes** a full cold email following the Sav framework (see below)
6. **Lets you preview and edit** each draft in the browser before sending
7. **Sends** directly via Gmail API — no copy-pasting

---

## The Email Framework (Sav's $500k Method)

Every email is built around four principles:

### 1. Pattern Interrupt Subject Line
Chosen dynamically based on what the research reveals:
- `"Is [Company] taking on more clients?"` — when they seem growth-focused or hiring
- `"Q from your neighbor, Darius"` — when a local/community angle fits
- `"Question for [First Name]"` — for a direct personal approach

### 2. Humble Framing (The Student Angle)
> *"Been getting an AI agency up and running recently to help businesses..."*

Being transparent about early-stage status lowers the prospect's defensive wall. It's a pattern interrupt in itself — most agencies sound corporate and established.

### 3. Zero-Risk Offer
Two non-negotiables in every email:
- *"You wouldn't owe me anything unless it actually drives results."*
- *"I'm willing to build it out completely for free just to use your business as a case study."*

This collapses the trust gap when you don't yet have a long track record.

### 4. Low-Pressure CTA
Always a 2-minute Loom video — never a meeting request. The video pre-sells the prospect before they ever hop on a call.

---

## Tech Stack

| Layer | What | Why |
|---|---|---|
| Backend | FastAPI (Python) | Async, fast, simple |
| Database | Supabase (PostgreSQL) | Free tier, persistent, cloud |
| Email sending | Gmail API (OAuth 2.0) | Direct send from your inbox |
| Lead research | Tavily API | Live web search, free tier |
| Email composition | Gemini / OpenAI / Mistral | Switchable via UI |
| Email verification | DNS/MX check (free) | No paid service needed |
| Frontend | Vanilla HTML/JS + Tailwind CSS | No framework, loads instantly |
| Deployment | Railway (server) | Persistent process, no serverless timeouts |

---

## Architecture (WAT Framework)

This project follows the **WAT (Workflows, Agents, Tools)** pattern:

- **Workflows** (`workflows/`) — Markdown SOPs describing what to do and how
- **Agents** — The LLM (you / Claude) that reads instructions and coordinates tools
- **Tools** (`tools/`, `app/services/`) — Python scripts that do the actual deterministic work

The web app is the productionised version of the original CLI-based WAT pipeline.

---

## Pipeline (per lead)

```
CSV Upload
    ↓
Parse leads → insert to Supabase (status: pending)
    ↓
Background task starts
    ↓
[1] Email verify — DNS/MX check
    → invalid domain → status: failed
    → uncertain/valid → continue
    ↓
[2] Tavily research — live web search for news, job postings, reviews
    ↓
[3] Gemini generates icebreaker (1 sentence, specific, human-sounding)
    ↓
[4] LLM composes full email (subject + body following Sav framework)
    ↓
status: ready
    ↓
You preview/edit in browser → Send via Gmail API
```

---

## Project Structure

```
reach-out/
├── app/
│   ├── main.py               # FastAPI — all routes
│   ├── database.py           # Supabase client
│   ├── services/
│   │   ├── llm.py            # LLM abstraction (Gemini / OpenAI / Mistral)
│   │   ├── pipeline.py       # Background processing per lead
│   │   ├── csv_parser.py     # Apollo CSV parser
│   │   ├── email_verify.py   # DNS/MX email checker
│   │   └── gmail.py          # OAuth + send
│   └── static/
│       └── index.html        # Full single-page UI
├── tools/                    # Original CLI scripts (kept for reference)
├── workflows/                # WAT framework SOPs
├── agency_context.json       # Your settings (name, value prop, LLM choice)
├── .env                      # API keys — never committed
├── requirements.txt
├── Procfile                  # Railway start command
└── railway.toml              # Railway config
```

---

## Supabase Schema

```sql
campaigns         -- one row per CSV upload
  id, name, total_leads, processed_leads, status, created_at

leads             -- one row per person
  id, campaign_id, first_name, last_name, email, company, title
  email_valid, research_notes, icebreaker
  subject_line, email_draft
  status, error_message, sent_at, reply_status, created_at
```

Lead statuses: `pending → verifying → researching → composing → ready → sent` (or `failed`)

---

## Configuration

### `.env` — API keys
```env
TAVILY_API_KEY=...
GEMINI_API_KEY=...
OPENAI_API_KEY=...       # optional
MISTRAL_API_KEY=...      # optional
SUPABASE_URL=...
SUPABASE_KEY=...
GMAIL_SENDER=you@gmail.com
OAUTH_REDIRECT_URI=http://localhost:8000/auth/gmail/callback
```

### Settings UI (gear icon in the app)
- Your first name
- Agency name (optional)
- Value proposition
- Portfolio link (optional)
- AI model — switch between Gemini, OpenAI, Mistral without touching code

---

## Running Locally

```bash
cd reach-out
uvicorn app.main:app --reload
```

Open `http://localhost:8000`

**First-time setup:**
1. Click the gear icon → fill in your settings
2. Click **Connect Gmail** → authorize your Google account (one-time)
3. Upload a CSV → watch leads process in real time
4. Preview/edit drafts → send

---

## Deploying to Railway

1. Push this repo to GitHub
2. Connect Railway to the repo (it auto-detects `Procfile`)
3. Add all `.env` variables in Railway's environment settings
4. Change `OAUTH_REDIRECT_URI` to `https://your-app.railway.app/auth/gmail/callback`
5. Add that same URL as an authorized redirect URI in Google Cloud Console

---

## Deliverability Rules (from the framework)

- Max **30 emails/day** per Gmail inbox
- Never blast your full list in one day — spread over multiple days
- Monitor reply rates as your compass:
  - **< 2%** — deliverability or list problem
  - **2–5%** — copy/offer needs work
  - **5–10%** — golden zone, scale it
  - **> 10%** — exceptional, go hard

---

## Reply Tracking

Update **Reply Status** manually in Supabase (or via the app) as replies come in:
- `positive` — interested
- `negative` — not interested
- `bounce` — bounced (mark email as invalid)

Track which industries and company sizes reply positively — double down on what works.
