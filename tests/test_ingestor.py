import pytest

from src.ingestor import Ingestor, IngestionFilters


class DummyClient:
    async def list_repos(self, user_or_org):
        return [
            {"id": 1, "name": "demo", "owner": {"login": "acme"}},
        ]

    async def list_pull_requests(self, repo, state="open", since=None):
        return [
            {"id": 2, "title": "pr", "created_at": "2024-01-01T00:00:00Z", "base": {"repo": {"id": 1}}},
        ]

    async def list_issues(self, repo, state="open", since=None):
        return [
            {"id": 3, "title": "issue", "created_at": "2024-01-01T00:00:00Z", "repository": {"id": 1}},
        ]


@pytest.mark.asyncio
async def test_ingest_all_basic():
    client = DummyClient()
    ingestor = Ingestor(client)  # type: ignore[arg-type]
    data = await ingestor.ingest_all("acme")
    assert "Repository" in data and data["Repository"]
    assert "PullRequest" in data and data["PullRequest"]
    assert "Issue" in data and data["Issue"]


