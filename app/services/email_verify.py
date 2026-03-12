"""
Free email verification via DNS MX record lookup.
Checks whether the email domain has a valid mail server.
Returns: True (valid), False (invalid), None (uncertain/risky)
"""

import dns.resolver

_cache: dict[str, bool | None] = {}


def verify_email(email: str) -> bool | None:
    """
    Returns:
        True  — domain has MX records, safe to send
        False — domain has no MX records or doesn't exist
        None  — DNS lookup failed (uncertain)
    """
    if "@" not in email:
        return False

    domain = email.split("@")[1].lower().strip()

    if domain in _cache:
        return _cache[domain]

    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=5)
        result = bool(answers)
    except dns.resolver.NXDOMAIN:
        result = False
    except dns.resolver.NoAnswer:
        result = False
    except Exception:
        result = None  # timeout or unknown error — treat as uncertain

    _cache[domain] = result
    return result
