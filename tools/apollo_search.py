"""
Lead importer — reads a CSV exported from Apollo, LinkedIn, or any niche directory
and writes the leads to Google Sheets.

Apollo's free plan allows searching and exporting via the web UI at app.apollo.io.
Export your list as CSV, drop it in .tmp/, then run this script.

Usage:
    python tools/apollo_search.py --csv .tmp/apollo_export.csv

Expected CSV columns (Apollo export uses these names by default):
    First Name, Last Name, Company, Title, Email

Any extra columns are ignored. Column names are matched case-insensitively.
"""

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.sheets_manager import append_leads

# Map common CSV column name variants to our internal field names
COLUMN_MAP = {
    "first name":  "first_name",
    "firstname":   "first_name",
    "first":       "first_name",
    "last name":   "last_name",
    "lastname":    "last_name",
    "last":        "last_name",
    "company":     "company",
    "organization":"company",
    "company name":"company",
    "title":       "title",
    "job title":   "title",
    "position":    "title",
    "email":       "email",
    "email address":"email",
    "work email":  "email",
}


def read_csv(path: str) -> list[dict]:
    leads = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            lead = {}
            for col, value in row.items():
                key = COLUMN_MAP.get(col.strip().lower())
                if key:
                    lead[key] = value.strip()
            # Only include rows that have at least a name or company
            if lead.get("first_name") or lead.get("company"):
                leads.append(lead)
    return leads


def main():
    parser = argparse.ArgumentParser(description="Import leads from a CSV into Google Sheets")
    parser.add_argument("--csv", required=True, help="Path to CSV file (e.g. .tmp/apollo_export.csv)")
    args = parser.parse_args()

    if not os.path.exists(args.csv):
        print(f"File not found: {args.csv}")
        sys.exit(1)

    print(f"Reading {args.csv}...")
    leads = read_csv(args.csv)
    print(f"Found {len(leads)} leads.")

    if leads:
        append_leads(leads)
        print("Leads written to Google Sheets.")
    else:
        print("No valid leads found. Check that your CSV has the right column names.")
        print("Expected: First Name, Last Name, Company, Title, Email")


if __name__ == "__main__":
    main()
