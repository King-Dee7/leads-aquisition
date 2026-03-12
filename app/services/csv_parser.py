"""
Parse Apollo CSV exports (and generic lead CSVs) into a list of lead dicts.
Handles Apollo's default column names and normalises them to our schema.
"""

import csv
import io
from typing import List, Dict

# Map Apollo column names → our field names (case-insensitive)
COLUMN_MAP = {
    "first name": "first_name",
    "last name": "last_name",
    "email": "email",
    "company": "company",
    "company name": "company",
    "company name for emails": "company",
    "account": "company",
    "title": "title",
    "person linkedin url": "linkedin_url",
    "website": "website",
    "company website": "website",
}


def parse_csv(content: bytes) -> List[Dict]:
    """
    Parse CSV bytes into a list of lead dicts.
    Returns only rows that have at least an email address.
    """
    try:
        text = content.decode("utf-8-sig")  # handle BOM from Excel exports
    except UnicodeDecodeError:
        try:
            text = content.decode("cp1252") # Windows default often used by Excel
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    # Build a normalised header map
    header_map = {}
    for col in (reader.fieldnames or []):
        normalised = col.strip().lower()
        if normalised in COLUMN_MAP:
            header_map[col] = COLUMN_MAP[normalised]

    leads = []
    for row in reader:
        lead = {}
        for raw_col, field in header_map.items():
            lead[field] = (row.get(raw_col) or "").strip()

        # Skip rows with no email
        if not lead.get("email"):
            continue

        leads.append(lead)

    return leads
