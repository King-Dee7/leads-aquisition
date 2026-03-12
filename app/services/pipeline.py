"""
Background pipeline: for each lead in a campaign, runs:
  1. Email verification (DNS/MX)
  2. Tavily research + Gemini icebreaker
  3. Gemini email composition
Updates Supabase at each step.
"""

import os
import requests
from dotenv import load_dotenv

from app.database import db
from app.services.email_verify import verify_email
from app.services.llm import generate

load_dotenv()

TAVILY_URL = "https://api.tavily.com/search"


def _update_lead(lead_id: str, data: dict):
    db.table("leads").update(data).eq("id", lead_id).execute()


def _research(first_name: str, last_name: str, company: str, title: str, linkedin: str = "", website: str = "") -> str:
    api_key = os.getenv("TAVILY_API_KEY")
    query = f"{first_name} {last_name} {title} {company} recent news achievements milestones"
    if linkedin:
        query += f" site:linkedin.com/in/ {linkedin}"
    if website:
        query += f" site:{website}"
    
    resp = requests.post(
        TAVILY_URL,
        json={
            "api_key": api_key,
            "query": query,
            "search_depth": "basic",
            "max_results": 3,
            "include_answer": True,
        },
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    answer = data.get("answer", "")
    if answer:
        return answer.strip()
    snippets = [r.get("content", "") for r in data.get("results", [])[:3]]
    return " ".join(snippets).strip() or f"{title} at {company}"


def _icebreaker(first_name: str, last_name: str, company: str, title: str, research: str) -> str:
    company_text = f" at {company}" if company else ""
    prompt = f"""You are writing a cold email opener for an automation agency.

Lead: {first_name} {last_name}, {title}{company_text}
Research: {research}

Write ONE short, genuine icebreaker sentence (max 20 words) that:
- References something specific from the research (not generic)
- Sounds like it was written by a real person, not a bot
- Does NOT mention automation, AI, or your services
- Is conversational and natural, not flattering or sycophantic
- Uses plain punctuation only - no em dashes or special characters

Output only the icebreaker sentence, nothing else."""
    return generate(prompt).strip('"')


def _compose(lead: dict, context: dict) -> tuple[str, str]:
    portfolio_line = (
        f"\nYou can view some of my work here: {context['portfolio_link']}\n"
        if context.get("portfolio_link") else ""
    )
    prompt = f"""You are writing a cold outreach email for {context['sender_first_name']} from {context['agency_name']}, an AI automation agency.

Lead details:
- Name: {lead.get('first_name', '')} {lead.get('last_name', '')}
- Title: {lead.get('title', '')}
- Company: {lead.get('company', '') or 'their business'}
- Icebreaker (opening line, use verbatim): {lead.get('icebreaker', '')}
- Research notes (use to identify a specific pain point): {lead.get('research_notes', '')}

Agency value prop: {context['value_prop']}

Follow this EXACT structure and tone. Study these two real examples carefully:

EXAMPLE 1:
SUBJECT: Is Aura Family taking on more clients?
BODY:
Hi Aura Family Team,

I came across your ad and saw you guys were hiring so I thought I'd reach out.

I'm {context['sender_first_name']} and I've been getting an AI agency up and running recently to help businesses automate the admin and repetitive side of things to save time, cut costs and uncover hidden profit.

I noticed you're looking to bring on a client relations specialist, which tells me managing patient communication and follow-ups is essential to you. I put together an AI-driven system that automatically takes care of appointment reminders and bookings, follow-up messages, review requests, and new patient nurturing so your team can focus more on delivering great care.

Will this be of interest? You wouldn't owe me anything unless it actually drives results. And I am willing to build it out completely for free just to use your business as a case study.

Please let me know if I can send over a 2-min video showcasing how it works?

Appreciate the time,
{context['sender_first_name']}.

EXAMPLE 2:
SUBJECT: Is Niobe Beauty taking on more clients?
BODY:
Hi Niobe Beauty,

Saw you guys were local and really liked the services listed on your site. Thought I'd reach out.

I'm {context['sender_first_name']} and I've been getting an AI agency up and running recently to help businesses with AI-driven automations that save them time, cut costs and uncover hidden profit.

I noticed a few online comments mentioning dropped calls and long wait times. I put together an AI-driven customer service and booking system that ensures zero missed calls and instant client follow-ups with no added headcount.

Would this be of interest? You wouldn't owe me anything unless it actually fixes the response times and drives results. I am willing to build it out completely for free just to use your business as a case study.

Let me know if I can send over a 90-second video showcasing how it works, or if you want to just talk.

Appreciate the time,
{context['sender_first_name']}.

P.S. I genuinely would love your thoughts on this system even if it isn't quite the fit.

Now write a fresh email for the lead above following the same structure and tone. Rules:
- Subject: Pick the most fitting option from these three patterns based on the research:
    1. "Is [Company] taking on more clients?" - use when they seem growth-focused or hiring
    2. "Q from your neighbor, {context['sender_first_name']}" - use when local/community angle fits
    3. "Question for [First Name]" - use for a direct, personal approach
  Do NOT always use the same pattern. Choose based on what the research reveals about the lead.
- Open with the icebreaker verbatim as the first body line
- Next line: "I'm {context['sender_first_name']} and I've been getting an AI agency up and running recently to help businesses [value_prop]."
- Use the research notes to identify ONE specific pain point and propose a tailored AI solution for it
- Always include: "You wouldn't owe me anything unless it actually drives results. And I am willing to build it out completely for free just to use your business as a case study."
- CTA: ask permission to send a 2-min video (or 90-second video)
- Sign off: "Appreciate the time, {context['sender_first_name']}."
- Add a P.S. only if it feels natural ("I genuinely would love your thoughts even if it isn't quite the fit.")
- Total body: 8-12 lines max
- Tone: warm, sincere, humble - like a real person writing to a neighbour, not a sales bot
- NEVER use em dashes. Use plain punctuation only (commas, periods, hyphens).
{portfolio_line}
Output format (use exactly these labels):
SUBJECT: [subject line]
BODY:
[email body]"""

    raw = generate(prompt).replace("\u2014", "-").replace("\u2013", "-")

    subject = ""
    body = ""
    if "SUBJECT:" in raw and "BODY:" in raw:
        parts = raw.split("BODY:", 1)
        subject = parts[0].replace("SUBJECT:", "").strip()
        body = parts[1].strip()
    else:
        lines = raw.split("\n")
        subject = lines[0].replace("Subject:", "").replace("SUBJECT:", "").strip()
        body = "\n".join(lines[1:]).strip()

    return subject, body


def process_campaign(campaign_id: str, agency_context: dict):
    """
    Main pipeline runner. Called as a background task.
    Processes all pending leads in the campaign sequentially.
    """
    # Fetch all pending leads for this campaign
    result = db.table("leads").select("*").eq("campaign_id", campaign_id).eq("status", "pending").execute()
    leads = result.data or []

    for lead in leads:
        lead_id = lead["id"]
        try:
            # Step 1: Verify email
            _update_lead(lead_id, {"status": "verifying"})
            valid = verify_email(lead.get("email", ""))
            _update_lead(lead_id, {"email_valid": valid if valid is not None else None})

            # Skip invalid emails (but keep risky/uncertain ones)
            if valid is False:
                _update_lead(lead_id, {"status": "failed", "error_message": "Invalid email domain (no MX records)"})
                _increment_processed(campaign_id)
                continue

            # Step 2: Research + icebreaker
            _update_lead(lead_id, {"status": "researching"})
            research = _research(
                lead.get("first_name", ""),
                lead.get("last_name", ""),
                lead.get("company", ""),
                lead.get("title", ""),
                lead.get("linkedin_url", ""),
                lead.get("website", ""),
            )
            icebreaker = _icebreaker(
                lead.get("first_name", ""),
                lead.get("last_name", ""),
                lead.get("company", ""),
                lead.get("title", ""),
                research,
            )
            _update_lead(lead_id, {"research_notes": research, "icebreaker": icebreaker})

            # Step 3: Compose email
            _update_lead(lead_id, {"status": "composing"})
            lead["icebreaker"] = icebreaker  # inject for compose
            subject, body = _compose(lead, agency_context)
            _update_lead(lead_id, {
                "subject_line": subject,
                "email_draft": body,
                "status": "ready",
            })

        except Exception as e:
            _update_lead(lead_id, {"status": "failed", "error_message": str(e)[:500]})

        _increment_processed(campaign_id)

    # Mark campaign as ready when all leads are done
    db.table("campaigns").update({"status": "ready"}).eq("id", campaign_id).execute()


def _increment_processed(campaign_id: str):
    """Increment the processed_leads counter on the campaign."""
    result = db.table("campaigns").select("processed_leads").eq("id", campaign_id).execute()
    current = (result.data or [{}])[0].get("processed_leads", 0)
    db.table("campaigns").update({"processed_leads": current + 1}).eq("id", campaign_id).execute()
