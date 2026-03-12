"""
Lead research via Tavily (free tier: 1000 searches/month) — for each verified
lead with no icebreaker, searches the web for relevant info about the person/company
and generates a personalized icebreaker line using Claude.

Sign up free at: https://tavily.com

Usage:
    python tools/research_lead.py          # process all unresearched verified leads
    python tools/research_lead.py --row 5  # process a single row
"""

import argparse
import os
import sys
import requests
import google.generativeai as genai
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.sheets_manager import get_all_leads, update_row

load_dotenv()

TAVILY_URL = "https://api.tavily.com/search"


def research_lead(first_name: str, last_name: str, company: str, title: str) -> str:
    """Use Tavily to find relevant info about the lead/company."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY not set in .env")

    query = (
        f"{first_name} {last_name} {title} {company} "
        f"recent news achievements milestones"
    )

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

    # Prefer the AI-generated answer summary; fall back to raw result snippets
    answer = data.get("answer", "")
    if answer:
        return answer.strip()

    snippets = [r.get("content", "") for r in data.get("results", [])[:3]]
    return " ".join(snippets).strip() or f"{title} at {company}"


def generate_icebreaker(
    first_name: str, last_name: str, company: str, title: str, research: str
) -> str:
    """Use Gemini to write a single personalized icebreaker line."""
    genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
    model = genai.GenerativeModel("gemini-1.5-flash")

    prompt = f"""You are writing a cold email opener for an automation agency.

Lead: {first_name} {last_name}, {title} at {company}
Research: {research}

Write ONE short, genuine icebreaker sentence (max 20 words) that:
- References something specific from the research (not generic)
- Sounds like it was written by a real person, not a bot
- Does NOT mention automation, AI, or your services
- Is conversational and natural, not flattering or sycophantic
- Uses plain punctuation only - no em dashes or special characters

Output only the icebreaker sentence, nothing else."""

    response = model.generate_content(prompt)
    return response.text.strip().strip('"')


def process_lead(lead: dict):
    row = lead["_row"]
    first  = lead.get("first_name", "")
    last   = lead.get("last_name", "")
    company = lead.get("company", "")
    title  = lead.get("title", "")

    print(f"  Researching {first} {last} at {company}...")
    research   = research_lead(first, last, company, title)
    icebreaker = generate_icebreaker(first, last, company, title, research)

    update_row(row, {
        "research_notes": research,
        "icebreaker":     icebreaker,
    })
    print(f"  Icebreaker: {icebreaker}")


def main():
    parser = argparse.ArgumentParser(description="Research leads and generate icebreakers")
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
            if l.get("email_status") == "verified" and not l.get("icebreaker")
        ]

    print(f"{len(to_process)} leads to research.")
    for i, lead in enumerate(to_process, 1):
        print(f"[{i}/{len(to_process)}]")
        try:
            process_lead(lead)
        except Exception as e:
            print(f"  ERROR: {e}")

    print("Done.")


if __name__ == "__main__":
    main()
