"""Demo mode: a rule-based stand-in for Claude, so the tool runs without an API key.

It is deliberately simple. It shows the workflow (search, suggestion, approval) and gives tests
something deterministic; the real triage comes from triage_with_claude.
"""

from __future__ import annotations

import re

from .kb import Article
from .triage import Ticket, Triage, check, redact

RULES = [  # (pattern, category, priority, escalate reason)
    (r"clicked|entered my password|approved (one|it|the|a)\b|approved .*(prompt|notification)|didn'?t (ask|start|request)|ransom|encrypted files",
     "security", "P1", "possible account takeover or malware"),
    (r"wire|bank (details|account)|payoff|gift card", "security", "P1", "payment fraud risk"),
    (r"(whole|entire|all of) (store|service|showroom|department).*(down|can'?t|no internet)|nobody can|no one can",
     "network", "P1", "store-wide outage"),
    (r"phish|suspicious|spam|scam", "security", "P3", ""),
    (r"password|locked out|mfa|authenticator|sign in|log ?in", "account_access", "P3", ""),
    (r"new hire|starting|start date|onboard", "onboarding", "P4", ""),
    (r"print|scan|copier|toner", "printing", "P3", ""),
    (r"wi-?fi|wireless|internet|network", "network", "P3", ""),
    (r"outlook|email|mailbox|calendar", "email", "P3", ""),
    (r"\bdms\b|deal|f&i", "dms", "P2", ""),
]


def triage_offline(ticket: Ticket, articles: list[Article]) -> Triage:
    text = redact(f"{ticket.subject}\n{ticket.body}")[0].lower()
    category, priority, reason = "other", "P4", ""
    for pattern, cat, pri, why in RULES:
        if re.search(pattern, text):
            category, priority, reason = cat, pri, why
            break
    steps = []
    for article in articles[:1]:
        steps = [re.sub(r"^\d+\.\s*", "", line).strip() for line in article.body.splitlines() if re.match(r"\d+\.", line)]
    name = (ticket.requester or "there").split()[0]
    if reason:
        reply = (f"Hi {name}, thanks for reporting this right away. We're treating it as urgent and a technician "
                 "will contact you within 15 minutes. Please don't use the affected account or device until then.")
    else:
        reply = (f"Hi {name}, thanks for the details. We've picked up your ticket and a technician will follow up "
                 "shortly with next steps.")
    data = {
        "category": category, "priority": priority,
        "summary": ticket.subject.strip() or text[:80],
        "suggested_steps": steps or ["No matching article: gather details and assign to a technician."],
        "kb_articles_used": [a.id for a in articles[:1]],
        "missing_info": [] if ticket.store else ["Which store is this?"],
        "escalate": bool(reason), "escalate_reason": reason,
        "draft_reply": reply, "confidence": "low",
    }
    return check(data, ticket, articles, source="demo rules (no AI)")
