"""Ingestion orchestrator for Port Ocean GitHub integration.

Fetches repositories, pull requests, issues, and selected files, and maps them
to Port entities using the mapper module.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .client import GitHubClient
from . import mapper
from .config import FilterConfig


LOGGER = logging.getLogger("port_ocean.github.ingestor")


PR_STATES = {"open", "closed", "merged"}
ISSUE_STATES = {"open", "closed"}


def _since_days(days: int) -> datetime:
    return datetime.utcnow() - timedelta(days=days)


@dataclass
class IngestionFilters:
    pr_state: str = "open"  # open|closed|merged
    pr_since_days: int = 30
    issue_state: str = "open"  # open|closed
    issue_since_days: int = 30
    file_extensions: Sequence[str] = (".yaml", ".yml", ".json", ".md", ".py")


class Ingestor:
    def __init__(self, client: GitHubClient) -> None:
        self.client = client

    async def ingest_repositories(self, user_or_org: str) -> List[Dict[str, Any]]:
        repos = await self.client.list_repos(user_or_org)
        LOGGER.info("Fetched %d repositories for %s", len(repos), user_or_org)
        return [mapper.map_repo(r) for r in repos]

    async def ingest_pull_requests(self, repo: str, filters: Optional[IngestionFilters | FilterConfig] = None) -> List[Dict[str, Any]]:
        filters = filters or IngestionFilters()
        state = filters.pr_state
        if state not in PR_STATES:
            raise ValueError(f"Invalid PR state: {state}")
        since_dt = _since_days(filters.pr_since_days)
        # GitHub API does not have a direct 'merged' state on list endpoint; we post-filter
        gh_state = "closed" if state in {"closed", "merged"} else "open"
        prs = await self.client.list_pull_requests(repo, state=gh_state, since=since_dt)
        if state == "merged":
            prs = [p for p in prs if p.get("merged_at")]
        LOGGER.info("Fetched %d pull requests for %s (state=%s)", len(prs), repo, state)
        return [mapper.map_pr(p) for p in prs]

    async def ingest_issues(self, repo: str, filters: Optional[IngestionFilters | FilterConfig] = None) -> List[Dict[str, Any]]:
        filters = filters or IngestionFilters()
        state = filters.issue_state
        if state not in ISSUE_STATES:
            raise ValueError(f"Invalid issue state: {state}")
        since_dt = _since_days(filters.issue_since_days)
        issues = await self.client.list_issues(repo, state=state, since=since_dt)
        LOGGER.info("Fetched %d issues for %s (state=%s)", len(issues), repo, state)
        return [mapper.map_issue(i) for i in issues]

    async def ingest_files(
        self,
        repo: str,
        file_paths: Optional[Iterable[str]] = None,
        repo_id: Optional[str] = None,
        filters: Optional[IngestionFilters | FilterConfig] = None,
    ) -> List[Dict[str, Any]]:
        """Ingest a set of files by path.

        Note: For simplicity we expect explicit file paths (e.g., discovered elsewhere).
        """
        results: List[Dict[str, Any]] = []
        # Discover files if not provided
        discovered: List[str] = []
        filters = filters or IngestionFilters()
        if file_paths is None:
            tree = await self.client.list_repo_tree(repo)
            for node in tree:
                if node.get("type") == "blob":
                    path = node.get("path", "")
                    file_exts = getattr(filters, "file_extensions", IngestionFilters().file_extensions)
                    if any(path.endswith(ext) for ext in file_exts):
                        discovered.append(path)
        paths = list(file_paths or discovered)

        tasks = []
        for path in paths:
            tasks.append(self.client.get_file_contents(repo, path))
        for data in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(data, Exception):
                LOGGER.warning("Failed to fetch file: %s", data)
                continue
            results.append(mapper.map_file(data, repo_id=repo_id))
        return results

    async def ingest_all(
        self,
        user_or_org: str,
        repos: Optional[List[Dict[str, Any]]] = None,
        filters: Optional[IngestionFilters | FilterConfig] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Ingest repos, PRs, issues for an org/user.

        Returns a dict keyed by entity type.
        """
        filters = filters or IngestionFilters()
        repos_data = repos or await self.client.list_repos(user_or_org)
        repo_entities = [mapper.map_repo(r) for r in repos_data]

        pr_entities: List[Dict[str, Any]] = []
        issue_entities: List[Dict[str, Any]] = []

        async def _ingest_repo_related(owner_and_name: str, repo_id: str) -> None:
            prs = await self.ingest_pull_requests(owner_and_name, filters)
            issues = await self.ingest_issues(owner_and_name, filters)
            # Fill relations with known repo id if missing
            for e in prs:
                e.setdefault("relations", {})["repository"] = e.get("relations", {}).get("repository") or repo_id
            for e in issues:
                e.setdefault("relations", {})["repository"] = e.get("relations", {}).get("repository") or repo_id
            pr_entities.extend(prs)
            issue_entities.extend(issues)

        tasks = []
        for r in repos_data:
            owner = (r.get("owner") or {}).get("login") or (r.get("owner") or {}).get("name")
            name = r.get("name")
            if not owner or not name:
                continue
            repo_full = f"{owner}/{name}"
            repo_id = str(r.get("id")) if r.get("id") is not None else name
            tasks.append(_ingest_repo_related(repo_full, repo_id))

        await asyncio.gather(*tasks)

        return {
            "Repository": repo_entities,
            "PullRequest": pr_entities,
            "Issue": issue_entities,
        }


__all__ = [
    "Ingestor",
    "IngestionFilters",
]


