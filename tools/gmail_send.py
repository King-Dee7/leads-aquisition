"""
Gmail sender — sends composed cold emails via the Gmail API for all leads
that have an email draft but haven't been sent yet. Updates Sent + Date Sent columns.

First run will open a browser to authorize your Google account.
Credentials are saved to token.json (gitignored).

Usage:
    python tools/gmail_send.py              # send all ready drafts
    python tools/gmail_send.py --row 5      # send a single row
    python tools/gmail_send.py --dry-run    # preview without sending
"""

import argparse
import base64
import os
import sys
from datetime import datetime
from email.mime.text import MIMEText

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.sheets_manager import get_all_leads, update_row

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/gmail.send"]


def _get_gmail_service():
    creds = None
    token_path = "token_gmail.json"
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def send_email(to: str, subject: str, body: str, sender: str) -> str:
    """Send an email and return the message ID."""
    service = _get_gmail_service()
    message = MIMEText(body)
    message["to"]      = to
    message["from"]    = sender
    message["subject"] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    result = service.users().messages().send(
        userId="me",
        body={"raw": raw}
    ).execute()
    return result["id"]


def main():
    parser = argparse.ArgumentParser(description="Send cold emails via Gmail")
    parser.add_argument("--row",     type=int,  default=None,  help="Send a single sheet row")
    parser.add_argument("--dry-run", action="store_true",      help="Preview without sending")
    args = parser.parse_args()

    sender = os.getenv("GMAIL_SENDER")
    if not sender:
        raise ValueError("GMAIL_SENDER not set in .env")

    leads = get_all_leads()
    if not leads:
        print("No leads found in sheet.")
        return

    if args.row:
        target = [l for l in leads if l["_row"] == args.row]
        if not target:
            print(f"Row {args.row} not found.")
            return
        to_send = target
    else:
        to_send = [
            l for l in leads
            if l.get("email_draft")
            and l.get("email")
            and l.get("sent", "").upper() != "Y"
        ]

    print(f"{'[DRY RUN] ' if args.dry_run else ''}{len(to_send)} emails to send.")

    for i, lead in enumerate(to_send, 1):
        to      = lead["email"]
        subject = lead.get("subject_line", "(no subject)")
        body    = lead["email_draft"]
        name    = f"{lead.get('first_name')} {lead.get('last_name')} at {lead.get('company')}"

        print(f"[{i}/{len(to_send)}] {'Would send' if args.dry_run else 'Sending'} to {name} <{to}>")
        print(f"  Subject: {subject}")

        if args.dry_run:
            continue

        try:
            send_email(to, subject, body, sender)
            update_row(lead["_row"], {
                "sent":         "Y",
                "date_sent":    datetime.today().strftime("%Y-%m-%d"),
                "reply_status": "none",
            })
            print("  Sent.")
        except Exception as e:
            print(f"  ERROR: {e}")

    print("Done.")


if __name__ == "__main__":
    main()
