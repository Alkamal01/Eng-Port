"""GitHub webhook handling for Port Ocean integration.

Validates signatures and maps incoming events for PRs and Issues.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
from hashlib import sha256
from typing import Any, Dict, Optional, Tuple

from . import mapper


LOGGER = logging.getLogger("port_ocean.github.webhooks")


class SignatureError(Exception):
    pass


def _get_secret() -> Optional[str]:
    return os.getenv("GITHUB_WEBHOOK_SECRET")


def verify_signature(signature_header: str | None, payload: bytes) -> None:
    secret = _get_secret()
    if not secret:
        # If no secret configured, accept but warn (useful for local dev)
        LOGGER.warning("No GITHUB_WEBHOOK_SECRET set; skipping signature verification")
        return
    if not signature_header or not signature_header.startswith("sha256="):
        raise SignatureError("Missing or invalid X-Hub-Signature-256 header")
    provided_sig = signature_header.split("=", 1)[1]
    computed = hmac.new(secret.encode(), payload, sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, computed):
        raise SignatureError("Signature mismatch")


def handle_event(event_name: str, payload: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """Handle GitHub webhook events and return (entity_type, mapped_entity).

    Supported events:
    - pull_request: opened, closed (merged indicated by merged_at)
    - issues: opened, closed, reopened
    """
    if event_name == "pull_request":
        pr = payload.get("pull_request") or {}
        return "PullRequest", mapper.map_pr(pr)
    if event_name == "issues":
        issue = payload.get("issue") or {}
        # GitHub issue payload lacks repository object inside issue; attach from outer if present
        if "repository" in payload and "repository" not in issue:
            issue["repository"] = payload["repository"]
        return "Issue", mapper.map_issue(issue)
    raise ValueError(f"Unsupported event: {event_name}")


__all__ = [
    "verify_signature",
    "handle_event",
    "SignatureError",
]


