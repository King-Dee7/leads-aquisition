"""
Email verification via DNS/MX record checking — free alternative to paid services.

For each lead with no Email Status, checks:
1. If Apollo already marked it (verified/invalid), trust that and skip
2. Otherwise, do a DNS MX record lookup on the domain:
   - Domain has MX records → "verified" (domain accepts email)
   - No MX records → "invalid" (domain can't receive email)
   - Lookup fails → "risky" (uncertain, proceed with caution)

This won't catch individual bad addresses on valid domains (e.g. typos in the
username), but it eliminates hard bounces from completely dead domains.

Usage:
    python tools/verify_emails.py
"""

import os
import sys
import dns.resolver
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.sheets_manager import get_all_leads, update_cell

load_dotenv()

# Cache domain results so we don't re-query the same domain repeatedly
_domain_cache: dict[str, str] = {}


def check_domain(domain: str) -> str:
    """Check if a domain has MX records. Returns 'verified', 'invalid', or 'risky'."""
    if domain in _domain_cache:
        return _domain_cache[domain]

    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=5)
        status = "verified" if answers else "invalid"
    except dns.resolver.NXDOMAIN:
        status = "invalid"
    except dns.resolver.NoAnswer:
        # Domain exists but no MX record — no email
        status = "invalid"
    except Exception:
        # Timeout or other DNS error — mark as risky rather than invalid
        status = "risky"

    _domain_cache[domain] = status
    return status


def verify_email(email: str) -> str:
    """Verify an email address by checking its domain's MX records."""
    if "@" not in email:
        return "invalid"
    domain = email.split("@")[1].lower().strip()
    return check_domain(domain)


def main():
    leads = get_all_leads()
    if not leads:
        print("No leads found in sheet.")
        return

    # Skip leads already verified by Apollo or previously checked
    to_verify = [l for l in leads if l.get("email") and not l.get("email_status")]
    already_done = len(leads) - len(to_verify)
    print(f"{len(to_verify)} leads to verify ({already_done} already have a status).")

    verified = risky = invalid = 0
    for i, lead in enumerate(to_verify, 1):
        email = lead["email"]
        row   = lead["_row"]
        print(f"[{i}/{len(to_verify)}] Checking {email}...", end=" ")
        status = verify_email(email)
        update_cell(row, "email_status", status)
        print(status)
        if status == "verified": verified += 1
        elif status == "risky":  risky += 1
        else:                    invalid += 1

    print(f"\nDone. verified={verified}  risky={risky}  invalid={invalid}")
    print("Note: 'verified' means the domain accepts email — not that the exact address exists.")
    print("Skip 'invalid' rows. Use 'risky' rows at your own discretion.")


if __name__ == "__main__":
    main()
