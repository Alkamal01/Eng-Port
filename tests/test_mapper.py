from src.mapper import map_repo, map_pr, map_issue, map_file


def test_map_repo_basic():
    repo_json = {
        "id": 1,
        "name": "demo",
        "html_url": "https://github.com/acme/demo",
        "owner": {"login": "acme"},
        "stargazers_count": 10,
        "forks_count": 2,
    }
    entity = map_repo(repo_json)
    assert entity["identifier"] == "1"
    assert entity["properties"]["name"] == "demo"


def test_map_pr_status():
    pr_open = {"id": 2, "title": "feature", "created_at": "2024-01-01T00:00:00Z", "base": {"repo": {"id": 1}}}
    pr_closed = {
        "id": 3,
        "title": "fix",
        "created_at": "2024-01-01T00:00:00Z",
        "closed_at": "2024-01-02T00:00:00Z",
        "base": {"repo": {"id": 1}},
    }
    pr_merged = {
        "id": 4,
        "title": "merge",
        "created_at": "2024-01-01T00:00:00Z",
        "merged_at": "2024-01-02T00:00:00Z",
        "base": {"repo": {"id": 1}},
    }
    assert map_pr(pr_open)["properties"]["status"] == "open"
    assert map_pr(pr_closed)["properties"]["status"] == "closed"
    assert map_pr(pr_merged)["properties"]["status"] == "merged"


def test_map_issue_basic():
    issue = {
        "id": 5,
        "title": "bug",
        "created_at": "2024-01-01T00:00:00Z",
        "repository": {"id": 1},
    }
    entity = map_issue(issue)
    assert entity["identifier"] == "5"


def test_map_file_basic():
    file_json = {"path": "README.md", "size": 100, "sha": "abc"}
    entity = map_file(file_json, repo_id="1")
    assert entity["title"] == "README.md"
    assert entity["relations"]["repository"] == "1"


