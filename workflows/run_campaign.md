# Workflow: Run Campaign

## Objective
Take enriched leads (verified email + icebreaker) and compose personalized cold emails using the Sav framework, then send them via Gmail and track status in the sheet.

## Prerequisites
- Leads in sheet have: `Email Status = verified`, `Icebreaker` populated
- `tools/compose_email.py` has been updated with your real agency details (see Step 1)
- `credentials.json` is in the project root (Google OAuth — see Setup below)
- `.env` has: `ANTHROPIC_API_KEY`, `GMAIL_SENDER`, `GOOGLE_SHEETS_ID`

---

## Setup: Google OAuth (one-time)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → Enable **Gmail API** and **Google Sheets API**
3. Create OAuth 2.0 credentials (Desktop app) → download as `credentials.json` into project root
4. First time you run any Gmail or Sheets tool, a browser window will open to authorize your account
5. `token.json` and `token_gmail.json` are saved automatically (gitignored)

---

## Step 1: Configure Your Agency Details

Before composing, edit the `AGENCY_CONTEXT` block at the top of `tools/compose_email.py`:

```python
AGENCY_CONTEXT = {
    "sender_first_name": "YOUR_FIRST_NAME",
    "agency_name":       "YOUR_AGENCY_NAME",
    "case_study": (
        "Describe your best real result here in 1-2 sentences."
        "Be specific: who you helped, what you built, what outcome they got."
    ),
    "offer_outcome":   "what you're promising to deliver",
    "offer_timeframe": "in how many days",
    "risk_reversal":   "what happens if you don't deliver (e.g. you don't pay)",
}
```

The more specific and real your case study, the higher your reply rate.

---

## Step 2: Compose Emails

```bash
python tools/compose_email.py
```

This generates a subject line and full email body for every lead that has an icebreaker but no draft yet. Writes to **Subject Line** and **Full Email Draft** columns.

To compose for a single row:
```bash
python tools/compose_email.py --row 5
```

**Quality check before sending:** Open the sheet and read through 5–10 drafts. Look for:
- Does the icebreaker flow naturally into the rest of the email?
- Is the tone humble and conversational (not corporate)?
- Is the offer clear: outcome + timeframe + no-risk?
- Does the CTA ask for a Loom video, NOT a meeting?

If something looks off, edit the cell directly in the sheet. The tool only writes drafts — you always have final say.

---

## Step 3: Dry Run (preview)

Before sending anything real, run a dry run to see what would be sent:

```bash
python tools/gmail_send.py --dry-run
```

This prints recipient, subject, and confirms count without sending.

---

## Step 4: Send

```bash
python tools/gmail_send.py
```

Sends to all leads with a draft and `Sent != Y`. Updates:
- **Sent**: Y
- **Date Sent**: today's date
- **Reply Status**: none (starting state)

To send to a single row:
```bash
python tools/gmail_send.py --row 5
```

### Deliverability rules (from Sav's framework)
- Max 30 emails/day per Gmail inbox
- If running high volume: set up multiple Gmail accounts on separate domains
- Never blast your full list in one day — spread it over multiple days
- Monitor spam complaints — if people are marking you as spam, your copy or targeting needs work

---

## Step 5: Track Replies

Update **Reply Status** manually in the sheet as replies come in:
- `positive` — they're interested
- `negative` — not interested / unsubscribe
- `bounce` — email bounced (update Email Status to `invalid`)

Track your metrics per batch:
- **< 2% reply rate**: Lead list is wrong, or emails going to spam
- **2–5% reply rate**: Landing, but copy or offer needs work
- **5–10% reply rate**: Golden zone — scale this segment

Note company size and industry of positive replies in the **Notes** column so you can double down on what's working.

---

## Edge Cases
- Gmail auth fails: delete `token_gmail.json` and re-run to re-authorize
- Email bounces immediately: mark Email Status as `invalid`, do not retry
- High negative reply rate (angry responses): adjust the tone or targeting — the "pattern disrupt" isn't landing
- Compose produces generic emails: check that icebreakers are specific; generic icebreakers produce generic emails
