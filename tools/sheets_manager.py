"""
Google Sheets manager — shared utility for reading and writing lead data.

Sheet columns (1-indexed):
 A=1  First Name
 B=2  Last Name
 C=3  Company
 D=4  Title
 E=5  Email
 F=6  Email Status
 G=7  Research Notes
 H=8  Icebreaker
 I=9  Subject Line
 J=10 Full Email Draft
 K=11 Sent
 L=12 Date Sent
 M=13 Reply Status
 N=14 Notes
"""

import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
SHEET_NAME = "Leads"

COL = {
    "first_name":      1,
    "last_name":       2,
    "company":         3,
    "title":           4,
    "email":           5,
    "email_status":    6,
    "research_notes":  7,
    "icebreaker":      8,
    "subject_line":    9,
    "email_draft":     10,
    "sent":            11,
    "date_sent":       12,
    "reply_status":    13,
    "notes":           14,
}

HEADERS = [
    "First Name", "Last Name", "Company", "Title", "Email",
    "Email Status", "Research Notes", "Icebreaker", "Subject Line",
    "Full Email Draft", "Sent", "Date Sent", "Reply Status", "Notes"
]


def _get_service():
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as f:
            f.write(creds.to_json())
    return build("sheets", "v4", credentials=creds)


def _sheet_id():
    sheet_id = os.getenv("GOOGLE_SHEETS_ID")
    if not sheet_id:
        raise ValueError("GOOGLE_SHEETS_ID not set in .env")
    return sheet_id


def ensure_headers():
    """Create header row if the sheet is empty."""
    service = _get_service()
    result = service.spreadsheets().values().get(
        spreadsheetId=_sheet_id(),
        range=f"{SHEET_NAME}!A1:N1"
    ).execute()
    existing = result.get("values", [])
    if not existing:
        service.spreadsheets().values().update(
            spreadsheetId=_sheet_id(),
            range=f"{SHEET_NAME}!A1",
            valueInputOption="RAW",
            body={"values": [HEADERS]}
        ).execute()
        print("Headers written.")


def append_leads(leads: list[dict]):
    """
    Append a list of lead dicts to the sheet.
    Each dict should have keys matching COL (e.g. first_name, last_name, company, title, email).
    """
    ensure_headers()
    service = _get_service()
    rows = []
    for lead in leads:
        row = [""] * 14
        for key, col_idx in COL.items():
            row[col_idx - 1] = lead.get(key, "")
        rows.append(row)
    service.spreadsheets().values().append(
        spreadsheetId=_sheet_id(),
        range=f"{SHEET_NAME}!A1",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": rows}
    ).execute()
    print(f"Appended {len(rows)} leads.")


def get_all_leads() -> list[dict]:
    """Return all lead rows as a list of dicts (skips header row)."""
    service = _get_service()
    result = service.spreadsheets().values().get(
        spreadsheetId=_sheet_id(),
        range=f"{SHEET_NAME}!A1:N"
    ).execute()
    rows = result.get("values", [])
    if len(rows) <= 1:
        return []
    col_names = list(COL.keys())
    leads = []
    for i, row in enumerate(rows[1:], start=2):  # row 2 onward (1-indexed for Sheets)
        padded = row + [""] * (14 - len(row))
        lead = {col_names[j]: padded[j] for j in range(14)}
        lead["_row"] = i
        leads.append(lead)
    return leads


def update_cell(row: int, col_key: str, value: str):
    """Update a single cell by row number (1-indexed) and column key."""
    service = _get_service()
    col_idx = COL[col_key]
    col_letter = chr(ord("A") + col_idx - 1)
    range_notation = f"{SHEET_NAME}!{col_letter}{row}"
    service.spreadsheets().values().update(
        spreadsheetId=_sheet_id(),
        range=range_notation,
        valueInputOption="RAW",
        body={"values": [[value]]}
    ).execute()


def update_row(row: int, updates: dict):
    """Update multiple columns in a row. updates = {col_key: value, ...}"""
    for col_key, value in updates.items():
        update_cell(row, col_key, value)
