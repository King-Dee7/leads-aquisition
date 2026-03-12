"""
Gmail OAuth + send service.
Supports web-based OAuth flow so it works both locally and on Railway.
"""

import base64
import json
import os
from email.mime.text import MIMEText

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly"
]
TOKEN_PATH = "token_gmail.json"
CREDS_PATH = "credentials.json"


def _get_redirect_uri() -> str:
    return os.getenv("OAUTH_REDIRECT_URI", "http://localhost:8000/auth/gmail/callback")


_OAUTH_FLOW = None


def get_auth_url() -> str:
    """Return the Google OAuth URL to redirect the user to."""
    global _OAUTH_FLOW
    flow = Flow.from_client_secrets_file(
        CREDS_PATH,
        scopes=SCOPES,
        redirect_uri=_get_redirect_uri(),
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _OAUTH_FLOW = flow
    return auth_url


def handle_callback(code: str) -> None:
    """Exchange the auth code for a token and save it."""
    global _OAUTH_FLOW
    if _OAUTH_FLOW is not None:
        flow = _OAUTH_FLOW
    else:
        # Fallback if the server restarted during the OAuth flow
        flow = Flow.from_client_secrets_file(
            CREDS_PATH,
            scopes=SCOPES,
            redirect_uri=_get_redirect_uri(),
        )
    flow.fetch_token(code=code)
    creds = flow.credentials
    with open(TOKEN_PATH, "w") as f:
        f.write(creds.to_json())
    _OAUTH_FLOW = None


def is_authenticated() -> bool:
    """Check whether a valid Gmail token exists."""
    if not os.path.exists(TOKEN_PATH):
        return False
    try:
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
        if creds.valid:
            return True
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(TOKEN_PATH, "w") as f:
                f.write(creds.to_json())
            return True
    except Exception:
        pass
    return False


def _get_service():
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds.valid and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def send_email(to: str, subject: str, body: str) -> str:
    """Send an email and return the Gmail message ID."""
    sender = os.getenv("GMAIL_SENDER", "me")
    service = _get_service()

    message = MIMEText(body)
    message["to"] = to
    message["from"] = sender
    message["subject"] = subject
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

    result = service.users().messages().send(
        userId="me",
        body={"raw": raw},
    ).execute()
    return result["id"]
