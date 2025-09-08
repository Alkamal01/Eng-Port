import json
from fastapi.testclient import TestClient

from src.webhook_server import app


def test_webhook_end_to_end(monkeypatch):
    captured = {}

    async def fake_upsert(kind, entities):  # type: ignore[no-untyped-def]
        captured["kind"] = kind
        captured["entities"] = entities

    # Patch PortClient.upsert_entities used inside the route
    import src.webhook_server as ws

    class DummyPort:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def upsert_entities(self, kind, entities):
            await fake_upsert(kind, entities)

    monkeypatch.setattr(ws, "PortClient", lambda: DummyPort())

    client = TestClient(app)
    payload = {"pull_request": {"id": 123, "title": "demo", "base": {"repo": {"id": 1}}}}
    # No secret set, handler should skip verification
    headers = {"X-GitHub-Event": "pull_request"}
    resp = client.post("/webhook", content=json.dumps(payload), headers=headers)
    assert resp.status_code == 200
    assert captured["kind"] == "PullRequest"
    assert captured["entities"][0]["identifier"] == "123"


