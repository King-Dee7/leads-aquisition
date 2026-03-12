"""
Email composer — generates a full cold email (subject + body) using the Sav framework
via Gemini (free via Google AI Studio), for all leads that have an icebreaker
but no email draft yet.

Sav framework structure:
  1. Personalized icebreaker
  2. Social proof (case study)
  3. Offer: Outcome + Timeframe + Risk Reversal
  4. CTA: ask to send a short Loom video (NOT a 30-min call)

Tone: sincere, humble, conversational - NOT corporate or salesy.

Usage:
    python tools/compose_email.py           # process all ready leads
    python tools/compose_email.py --row 5   # process a single row

Edit the AGENCY_CONTEXT block below to match your real case studies and offer.
"""

import argparse
import os
import sys
import google.generativeai as genai
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.sheets_manager import get_all_leads, update_row

load_dotenv()

# ── Edit this to match your business ─────────────────────────────────────────
AGENCY_CONTEXT = {
    "sender_first_name": "YOUR_FIRST_NAME",
    "agency_name":       "YOUR_AGENCY_NAME",
    "case_study": (
        "I recently helped a beauty salon owner automate her bookings and client follow-ups — "
        "she went from juggling everything manually to hitting $10k MRR as a solo operator."
    ),
    "offer_outcome":   "book 10 qualified meetings",
    "offer_timeframe": "30 days",
    "risk_reversal":   "you don't pay a cent",
}
# ─────────────────────────────────────────────────────────────────────────────


def compose_email(lead: dict, context: dict) -> tuple[str, str]:
    """Returns (subject_line, email_body)."""
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
    model = genai.GenerativeModel("gemini-1.5-flash")

    prompt = f"""You are writing a cold email for {context['sender_first_name']} from {context['agency_name']},
an automation agency reaching out to potential clients.

Lead details:
- Name: {lead.get('first_name')} {lead.get('last_name')}
- Title: {lead.get('title')}
- Company: {lead.get('company')}
- Icebreaker: {lead.get('icebreaker')}

Agency context:
- Case study: {context['case_study']}
- Offer: {context['offer_outcome']} in {context['offer_timeframe']}, or {context['risk_reversal']}

Write a cold email following this EXACT structure:
1. Subject line (cliffhanger style - sounds like an internal message, NOT a sales pitch)
   Examples: "Q: Is [Company] taking on more clients?" or "Q from your neighbor, [First Name]"
2. Body:
   - Line 1: The icebreaker (use it verbatim)
   - 1-2 lines: Brief social proof using the case study
   - 2-3 lines: The offer (outcome + timeframe + risk reversal), written humbly - acknowledge you're still growing your agency
   - Final line: Low-pressure CTA asking permission to send a 90-second Loom video explaining exactly how it works (do NOT ask for a meeting)

Rules:
- Total email body: 6-8 lines max
- Tone: warm, sincere, humble - like a real person, not a sales bot
- No buzzwords, no "I hope this finds you well", no aggressive pitching
- First-person, conversational
- NEVER use em dashes or special characters. Use plain punctuation only (commas, periods, hyphens).

Output format (use exactly these labels):
SUBJECT: [subject line]
BODY:
[email body]"""

    response = model.generate_content(prompt)
    raw = response.text.strip()
    # Strip any em dashes that sneak through
    raw = raw.replace("\u2014", "-").replace("\u2013", "-")

    subject = ""
    body    = ""
    if "SUBJECT:" in raw and "BODY:" in raw:
        parts   = raw.split("BODY:", 1)
        subject = parts[0].replace("SUBJECT:", "").strip()
        body    = parts[1].strip()
    else:
        lines   = raw.split("\n")
        subject = lines[0].replace("Subject:", "").replace("SUBJECT:", "").strip()
        body    = "\n".join(lines[1:]).strip()

    return subject, body


def main():
    parser = argparse.ArgumentParser(description="Compose cold emails using the Sav framework")
    parser.add_argument("--row", type=int, default=None, help="Process a single sheet row number")
    args = parser.parse_args()

    leads = get_all_leads()
    if not leads:
        print("No leads found in sheet.")
        return

    if args.row:
        target = [l for l in leads if l["_row"] == args.row]
        if not target:
            print(f"Row {args.row} not found.")
            return
        to_process = target
    else:
        to_process = [
            l for l in leads
            if l.get("icebreaker") and not l.get("email_draft")
        ]

    print(f"{len(to_process)} emails to compose.")
    for i, lead in enumerate(to_process, 1):
        name = f"{lead.get('first_name')} {lead.get('last_name')} at {lead.get('company')}"
        print(f"[{i}/{len(to_process)}] Composing for {name}...")
        try:
            subject, body = compose_email(lead, AGENCY_CONTEXT)
            update_row(lead["_row"], {
                "subject_line": subject,
                "email_draft":  body,
            })
            print(f"  Subject: {subject}")
        except Exception as e:
            print(f"  ERROR: {e}")

    print("Done.")


if __name__ == "__main__":
    main()
