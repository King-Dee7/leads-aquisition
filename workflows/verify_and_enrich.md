# Workflow: Verify Emails & Enrich Leads

## Objective
Take raw leads from the sheet, verify their emails are real (to protect deliverability), then research each person and generate a personalized icebreaker line ready for email composition.

## Prerequisites
- Leads exist in the "Leads" sheet with Email column populated
- `.env` has: `MILLION_VERIFIER_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`

---

## Step 1: Verify Emails

Run email verification on all leads with no Email Status yet:

```bash
python tools/verify_emails.py
```

This calls MillionVerifier for each email and writes one of three statuses back:
- `verified` — safe to send
- `risky` — catchall or unknown; proceed with caution (skip if doing large volume)
- `invalid` — do not send

**Important:** Only proceed to Step 2 for leads with status `verified`.

### Deliverability rule
Never send to `invalid` addresses. Keep your bounce rate under 2% or Gmail will start throttling your account and your domain reputation will drop.

### Edge cases
- API key invalid: check `.env` and your MillionVerifier account
- Many `risky` results: common for catchall domains (e.g. company-wide email servers). You can include them at lower priority or skip entirely depending on your risk tolerance
- Script stops mid-run: safe to re-run — it skips leads already verified

---

## Step 2: Research Leads & Generate Icebreakers

For every verified lead, use Perplexity to find specific info about them and their company, then use Claude to write a personalized icebreaker.

```bash
python tools/research_lead.py
```

This processes all `verified` leads that don't have an icebreaker yet.

To process a single lead (by row number in the sheet):
```bash
python tools/research_lead.py --row 5
```

What this writes to the sheet per lead:
- **Research Notes** — raw Perplexity output (recent news, achievements, milestones)
- **Icebreaker** — one personalized opening line for the email

### Quality check
After running, spot-check 5–10 icebreakers in the sheet. Good icebreakers:
- Reference something specific (a product launch, a recent post, a company milestone)
- Sound human, not like a template
- Are 15–20 words max

If icebreakers are too generic (e.g. "I noticed you work at [Company]"), the Perplexity research probably didn't find anything useful. This is normal for smaller companies with no web presence. Options:
- Write the icebreaker manually in the sheet
- Use a softer generic opener (update the prompt in `tools/research_lead.py` if this happens often)

### Edge cases
- Perplexity returns no useful info: Claude will produce a weaker icebreaker. Flag the row and write it manually
- Rate limit on Perplexity API: add `time.sleep(1)` between calls in the script
- ANTHROPIC_API_KEY not set: check `.env`

---

## Expected Output
After both steps, each verified lead row in the sheet should have:
- `Email Status`: verified
- `Research Notes`: populated
- `Icebreaker`: populated

These leads are now ready for `workflows/run_campaign.md`.
