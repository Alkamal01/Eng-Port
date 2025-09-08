"""Mapping utilities to convert GitHub JSON into Port entities.

The output structures should align with `.port/spec.yaml` entity definitions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict


def _parse_dt(value: str | None) -> str | None:
    if value is None:
        return None
    # normalize to ISO8601 (GitHub already provides UTC Z format)
    try:
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        return dt.isoformat() + "Z"
    except Exception:  # noqa: BLE001
        return value


def map_repo(repo_json: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "identifier": str(repo_json.get("id")),
        "title": repo_json.get("name"),
        "properties": {
            "name": repo_json.get("name"),
            "url": repo_json.get("html_url"),
            "owner": (repo_json.get("owner") or {}).get("login"),
            "stars": repo_json.get("stargazers_count", 0),
            "forks": repo_json.get("forks_count", 0),
        },
    }


def map_pr(pr_json: Dict[str, Any]) -> Dict[str, Any]:
    repo_full = (pr_json.get("base") or {}).get("repo") or {}
    repo_id = str(repo_full.get("id")) if repo_full.get("id") is not None else None
    status = "merged" if pr_json.get("merged_at") else ("closed" if pr_json.get("closed_at") else "open")
    return {
        "identifier": str(pr_json.get("id")),
        "title": pr_json.get("title"),
        "properties": {
            "status": status,
            "created_at": _parse_dt(pr_json.get("created_at")),
            "merged_at": _parse_dt(pr_json.get("merged_at")),
        },
        "relations": {
            "repository": repo_id,
        },
    }


def map_issue(issue_json: Dict[str, Any]) -> Dict[str, Any]:
    repo_full = (issue_json.get("repository") or {})
    repo_id = str(repo_full.get("id")) if repo_full.get("id") is not None else None
    status = "closed" if issue_json.get("closed_at") else "open"
    return {
        "identifier": str(issue_json.get("id")),
        "title": issue_json.get("title"),
        "properties": {
            "status": status,
            "created_at": _parse_dt(issue_json.get("created_at")),
            "closed_at": _parse_dt(issue_json.get("closed_at")),
        },
        "relations": {
            "repository": repo_id,
        },
    }


def map_file(file_json: Dict[str, Any], repo_id: str | None = None) -> Dict[str, Any]:
    return {
        "identifier": file_json.get("sha") or file_json.get("path"),
        "title": file_json.get("path"),
        "properties": {
            "path": file_json.get("path"),
            "size": file_json.get("size"),
        },
        "relations": {
            "repository": repo_id,
        },
    }


__all__ = [
    "map_repo",
    "map_pr",
    "map_issue",
    "map_file",
]


