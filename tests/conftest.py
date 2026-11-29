import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from helpdesk.kb import load

ROOT = Path(__file__).parent.parent


class FakeClient:
    """Stands in for anthropic.Anthropic(): records requests and returns canned responses."""

    def __init__(self, *payloads, stop_reason="end_turn"):
        self.payloads = list(payloads)
        self.stop_reason = stop_reason
        self.requests = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.requests.append(kwargs)
        payload = self.payloads.pop(0) if self.payloads else {}
        text = payload if isinstance(payload, str) else json.dumps(payload)
        content = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)]
        return SimpleNamespace(content=content, stop_reason=self.stop_reason, model="claude-opus-5-5")


def answer(**overrides):
    base = {
        "category": "security", "priority": "P1", "summary": "User approved an MFA prompt they didn't start.",
        "suggested_steps": ["Reset the password", "Revoke sessions", "Check MFA methods"],
        "kb_articles_used": ["KB-001", "KB-005"], "missing_info": [], "escalate": True,
        "escalate_reason": "possible account takeover", "draft_reply": "Hi Jordan, thanks for telling us right away.",
        "confidence": "high",
    }
    base.update(overrides)
    return base


@pytest.fixture
def articles():
    return load(ROOT / "kb")
