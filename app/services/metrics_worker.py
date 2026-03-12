"""
Background scheduler to poll the Gmail API for replies and bounces.
Checks the inboxes of connected users to see if any sent emails have been
replied to or if a bounce message has been received.
"""
import os
import json
import base64
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from app.database import db
from app.services.gmail import is_authenticated, _get_service

load_dotenv()

# Check for replies every 30 minutes
POLL_INTERVAL_MINUTES = 30


def _parse_email_address(full_address: str) -> str:
    """Extracts just the email address from 'Name <email@domain.com>' format."""
    if "<" in full_address and ">" in full_address:
        return full_address.split("<")[1].split(">")[0].strip()
    return full_address.strip()


def poll_inbox_metrics():
    """
    Called periodically.
    Checks Gmail for new replies and bounces to update Supabase.
    """
    if not is_authenticated():
        return

    try:
        service = _get_service()
        
        # We only check emails from the last few days to save API calls
        # 'newer_than:7d' is a standard Gmail search operator
        query = "newer_than:7d"
        results = service.users().messages().list(userId='me', q=query).execute()
        messages = results.get('messages', [])

        if not messages:
            return

        for msg in messages:
            msg_id = msg['id']
            # Fetch message details using format=metadata to keep response small
            msg_detail = service.users().messages().get(userId='me', id=msg_id, format='metadata', metadataHeaders=['From', 'Subject', 'To']).execute()
            
            headers = msg_detail.get('payload', {}).get('headers', [])
            from_header = next((h['value'] for h in headers if h['name'] == 'From'), "")
            subject_header = next((h['value'] for h in headers if h['name'] == 'Subject'), "")
            
            sender_email = _parse_email_address(from_header)

            # Skip emails sent BY us
            my_email = os.getenv("GMAIL_SENDER", "")
            if sender_email == my_email:
                continue

            # 1. Check for Bounce / Delivery Failure
            # Usually comes from mailer-daemon@googlemail.com or postmaster@
            bounce_keywords = ["mailer-daemon", "postmaster", "delivery failure", "failure notice", "undeliverable"]
            if any(k in sender_email.lower() or k in subject_header.lower() for k in bounce_keywords):
                # We need to fetch the full body to see WHO bounced
                full_msg = service.users().messages().get(userId='me', id=msg_id, format='full').execute()
                snippet = full_msg.get('snippet', '')
                
                # We try to extract the exact bounced email address by checking all leads
                # that were recently sent. This is a heuristic approach.
                recent_leads = db.table("leads").select("id", "email").eq("status", "sent").execute().data or []
                for lead in recent_leads:
                    # If the lead's email is in the bounce snippet, mark them as bounced
                    if lead["email"] in snippet:
                        db.table("leads").update({"reply_status": "bounced"}).eq("id", lead["id"]).is_("reply_status", "null").execute()
                
                continue # Done processing this bounce message

            # 2. Check for Replies
            # If the sender's email matches one of our 'sent' leads
            # and it's a new message (we haven't marked them as replied yet)
            lead_match = db.table("leads").select("id").eq("email", sender_email).eq("status", "sent").is_("reply_status", "null").execute()
            leads_data = lead_match.data or []
            
            if leads_data:
                lead_id = leads_data[0]["id"]
                # Mark as 'positive' by default to signify a reply. 
                # User can manually change to 'negative' if needed.
                db.table("leads").update({
                    "reply_status": "positive",
                    "status": "done" # Marking the lead pipeline as complete
                }).eq("id", lead_id).execute()

    except Exception as e:
        print(f"Error polling inbox metrics: {e}")


# Create and configure the scheduler
poll_scheduler = BackgroundScheduler()
poll_scheduler.add_job(poll_inbox_metrics, "interval", minutes=POLL_INTERVAL_MINUTES)
