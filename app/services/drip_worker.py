"""
Background scheduler to process the email drip feed.
Checks for ready emails every few minutes and sends them one by one
while respecting the user's daily send limit.
"""
import os
import json
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from app.database import db
from app.services.gmail import is_authenticated, send_email

load_dotenv()

# We'll run the check every 5 minutes
DRIP_INTERVAL_MINUTES = 5

def _get_daily_limit() -> int:
    try:
        with open("agency_context.json", "r") as f:
            data = json.load(f)
            return data.get("daily_send_limit", 30)
    except Exception:
        return 30


def _get_sent_today_count() -> int:
    # Get start of today in UTC
    today_start = datetime.utcnow().strftime("%Y-%m-%dT00:00:00Z")
    
    # Supabase query: count leads where status is 'sent' and sent_at >= today_start
    result = db.table("leads").select("id", count="exact") \
        .eq("status", "sent") \
        .gte("sent_at", today_start) \
        .execute()
        
    return result.count if result.count is not None else 0


def process_drip_queue():
    """
    Called periodically. 
    1. Checks if we hit daily limit.
    2. If not, finds the oldest 'queued' lead and sends it.
    """
    if not is_authenticated():
        # Cannot send without Gmail connected
        return

    daily_limit = _get_daily_limit()
    sent_today = _get_sent_today_count()
    
    if sent_today >= daily_limit:
        return # Reached limit for today

    # Fetch exactly ONE lead that is queued to send, ordered by oldest first
    result = db.table("leads").select("*") \
        .eq("status", "queued") \
        .order("queued_at", desc=False) \
        .limit(1) \
        .execute()
        
    leads = result.data or []
    if not leads:
        return # Nothing to send

    lead = leads[0]
    lead_id = lead["id"]
    
    try:
        # Send the actual email
        send_email(
            to=lead["email"],
            subject=lead.get("subject_line", "(no subject)"),
            body=lead["email_draft"],
        )
        # Update database with success
        db.table("leads").update({
            "status": "sent",
            "sent_at": datetime.utcnow().isoformat() + "Z",
        }).eq("id", lead_id).execute()
        
    except Exception as e:
        # If it fails (e.g., Gmail API error, rate limit, invalid address),
        # mark it as failed so it doesn't block the queue forever.
        db.table("leads").update({
            "status": "failed",
            "error_message": f"Drip sending failed: {str(e)[:500]}"
        }).eq("id", lead_id).execute()


# Create and configure the scheduler
scheduler = BackgroundScheduler()
scheduler.add_job(process_drip_queue, "interval", minutes=DRIP_INTERVAL_MINUTES)
