from src.webhooks import verify_signature, SignatureError, handle_event


def test_verify_signature_no_secret(monkeypatch):
    monkeypatch.delenv("GITHUB_WEBHOOK_SECRET", raising=False)
    # Should not raise if secret not set
    verify_signature(None, b"{}")


def test_handle_pr_event():
    event, entity = handle_event("pull_request", {"pull_request": {"id": 1, "title": "x", "base": {"repo": {"id": 2}}}})
    assert event == "PullRequest"
    assert entity["identifier"] == "1"


def test_handle_issue_event():
    event, entity = handle_event("issues", {"issue": {"id": 3, "title": "y"}, "repository": {"id": 2}})
    assert event == "Issue"
    assert entity["identifier"] == "3"


