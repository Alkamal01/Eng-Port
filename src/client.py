"""
Async GitHub API client for Port Ocean integration.

Responsibilities:
- Authenticate using a token from the GITHUB_TOKEN environment variable.
- Provide async methods to list repositories, pull requests, issues, and fetch file contents.
- Handle retries with exponential backoff for transient errors and GitHub rate limiting.
- Provide structured logging for observability.

Notes:
- All HTTP calls are performed via aiohttp using async/await.
- Pagination is handled transparently for list endpoints.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, AsyncIterator, Dict, List, Optional

import aiohttp
from .http_adapter import AsyncHTTPClient, AsyncHTTPResponse


LOGGER = logging.getLogger("port_ocean.github.client")


class GitHubClientError(Exception):
    """Raised for non-retryable GitHub client errors."""


class GitHubRateLimitError(Exception):
    """Raised when GitHub rate limit is exceeded and not recoverable within retry policy."""


@dataclass
class RetryPolicy:
    max_attempts: int = 5
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 20.0

    def backoff(self, attempt: int) -> float:
        # Exponential backoff with jitter
        delay = min(self.base_delay_seconds * (2 ** (attempt - 1)), self.max_delay_seconds)
        # Add jitter up to 30% of computed delay
        jitter = delay * 0.3 * (os.getpid() % 7 + 1) / 8.0
        return delay + jitter


class GitHubClient:
    """Async GitHub API client with retry, backoff, and pagination support."""

    def __init__(
        self,
        token: Optional[str] = None,
        base_url: str = "https://api.github.com",
        retry_policy: Optional[RetryPolicy] = None,
        session: Optional[aiohttp.ClientSession] = None,
        user_agent: str = "port-ocean-github-integration/1.0",
        timeout_seconds: int = 30,
    ) -> None:
        self._token = token or os.getenv("GITHUB_TOKEN")
        if not self._token:
            LOGGER.warning("GITHUB_TOKEN not set; unauthenticated requests are heavily rate-limited")

        self._base_url = base_url.rstrip("/")
        self._retry_policy = retry_policy or RetryPolicy()
        self._external_session = session
        self._session: Optional[AsyncHTTPClient] = None
        self._timeout_seconds = timeout_seconds
        self._user_agent = user_agent

    async def __aenter__(self) -> "GitHubClient":
        await self._ensure_session()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[override]
        await self.close()

    async def _ensure_session(self) -> None:
        if self._session is None:
            headers = {
                "Accept": "application/vnd.github+json",
                "User-Agent": self._user_agent,
            }
            if self._token:
                headers["Authorization"] = f"Bearer {self._token}"
            self._session = AsyncHTTPClient(headers=headers, timeout=self._timeout_seconds)
            await self._session.__aenter__()

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
        self._session = None

    async def _request(self, method: str, path: str, **kwargs: Any) -> AsyncHTTPResponse:
        await self._ensure_session()
        assert self._session is not None

        url = f"{self._base_url}{path}"
        attempt = 0

        while True:
            attempt += 1
            try:
                LOGGER.debug("GitHub %s %s (attempt %d)", method, url, attempt)
                response = await self._session.request(method, url, **kwargs)

                # Handle rate limits and retryable status codes
                if response.status in {429, 500, 502, 503, 504}:
                    await self._maybe_sleep_rate_limit(response, attempt)
                    if attempt >= self._retry_policy.max_attempts:
                        return response
                    await self._sleep_backoff(attempt)
                    # adapter doesn't expose release; continue
                    continue

                if response.status == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
                    await self._maybe_sleep_rate_limit(response, attempt, enforce=True)
                    if attempt >= self._retry_policy.max_attempts:
                        return response
                    await self._sleep_backoff(attempt)
                    # adapter doesn't expose release; continue
                    continue

                return response
            except Exception as e:
                if attempt >= self._retry_policy.max_attempts:
                    raise
                delay = self._retry_policy.backoff(attempt)
                LOGGER.warning("Network error on %s %s: %s; retrying in %.2fs", method, url, e, delay)
                await asyncio.sleep(delay)

    async def _sleep_backoff(self, attempt: int) -> None:
        delay = self._retry_policy.backoff(attempt)
        LOGGER.info("Retrying after %.2fs (attempt %d)", delay, attempt)
        await asyncio.sleep(delay)

    async def _maybe_sleep_rate_limit(
        self, response: aiohttp.ClientResponse, attempt: int, enforce: bool = False
    ) -> None:
        remaining = response.headers.get("X-RateLimit-Remaining")
        reset = response.headers.get("X-RateLimit-Reset")
        if remaining == "0" and reset is not None:
            try:
                reset_ts = int(reset)
                now = int(datetime.utcnow().timestamp())
                sleep_seconds = max(0, reset_ts - now) + 1
            except ValueError:
                sleep_seconds = self._retry_policy.backoff(attempt)
            LOGGER.warning("Rate limited by GitHub. Sleeping for %ss (attempt %d)", sleep_seconds, attempt)
            await asyncio.sleep(sleep_seconds)
        elif enforce:
            delay = self._retry_policy.backoff(attempt)
            LOGGER.warning("HTTP %s with potential rate limit. Backing off %.2fs", response.status, delay)
            await asyncio.sleep(delay)

    async def _paginate(self, path: str, params: Optional[Dict[str, Any]] = None) -> AsyncIterator[Dict[str, Any]]:
        params = dict(params or {})
        params.setdefault("per_page", 100)
        page = 1
        while True:
            params["page"] = page
            resp = await self._request("GET", path, params=params)
            if resp.status >= 400:
                text = await resp.text()
                LOGGER.error("GitHub error %s on %s: %s", resp.status, path, text)
                raise GitHubClientError(f"GitHub API error {resp.status}: {text}")
            items: List[Dict[str, Any]] = resp._json or []
            if not items:
                break
            for item in items:
                yield item
            # GitHub pagination: if less than per_page, done
            if len(items) < int(params["per_page"]):
                break
            page += 1

    # Public API methods
    async def list_repos(self, user_or_org: str) -> List[Dict[str, Any]]:
        """List repositories for a user or org (public + private if token allows)."""
        path = f"/users/{user_or_org}/repos"
        # Try org endpoint if user fails is handled by GitHub; we rely on /users
        repos: List[Dict[str, Any]] = []
        async for repo in self._paginate(path):
            repos.append(repo)
        return repos

    async def list_pull_requests(
        self,
        repo: str,
        state: str = "open",
        since: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """List pull requests for a repository owned by the authenticated scope.

        repo should be in the form "owner/name".
        """
        owner, name = self._split_repo(repo)
        params: Dict[str, Any] = {"state": state, "sort": "created", "direction": "desc"}
        prs: List[Dict[str, Any]] = []
        async for pr in self._paginate(f"/repos/{owner}/{name}/pulls", params=params):
            if since is not None:
                created_at_str = pr.get("created_at")
                if created_at_str is not None and self._parse_github_ts(created_at_str) < since:
                    # Since results are sorted desc, once we hit older than since, we can stop
                    break
            prs.append(pr)
        return prs

    async def list_issues(
        self,
        repo: str,
        state: str = "open",
        since: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        owner, name = self._split_repo(repo)
        params: Dict[str, Any] = {"state": state, "sort": "created", "direction": "desc"}
        issues: List[Dict[str, Any]] = []
        async for issue in self._paginate(f"/repos/{owner}/{name}/issues", params=params):
            # Exclude PRs returned in the issues API
            if "pull_request" in issue:
                continue
            if since is not None:
                created_at_str = issue.get("created_at")
                if created_at_str is not None and self._parse_github_ts(created_at_str) < since:
                    break
            issues.append(issue)
        return issues

    async def get_file_contents(self, repo: str, path: str, ref: Optional[str] = None) -> Dict[str, Any]:
        """Fetch file metadata and decoded content for a given path in repo.

        Returns a dict containing at least: path, encoding, size, content (decoded str), sha.
        """
        owner, name = self._split_repo(repo)
        params: Dict[str, Any] = {}
        if ref:
            params["ref"] = ref
        resp = await self._request("GET", f"/repos/{owner}/{name}/contents/{path}", params=params)
        if resp.status >= 400:
            text = await resp.text()
            LOGGER.error("GitHub error %s on contents: %s", resp.status, text)
            raise GitHubClientError(f"GitHub API error {resp.status}: {text}")
        data: Dict[str, Any] = resp._json or {}
        content_b64 = data.get("content")
        encoding = data.get("encoding")
        if isinstance(content_b64, str) and encoding == "base64":
            try:
                decoded_bytes = base64.b64decode(content_b64)
                data["content_decoded"] = decoded_bytes.decode("utf-8", errors="replace")
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("Failed to decode base64 content for %s: %s", path, exc)
        return data

    async def list_repo_tree(self, repo: str, ref: Optional[str] = None, recursive: bool = True) -> List[Dict[str, Any]]:
        """List the git tree for a repository (paths and types)."""
        owner, name = self._split_repo(repo)
        # First, get default branch sha if ref not provided
        branch = ref
        if branch is None:
            resp = await self._request("GET", f"/repos/{owner}/{name}")
            if resp.status >= 400:
                raise GitHubClientError(f"Failed to get repo {repo}: {await resp.text()}")
            repo_info = resp._json or {}
            branch = (repo_info.get("default_branch") or "main")
        # Get branch sha
        resp_branch = await self._request("GET", f"/repos/{owner}/{name}/branches/{branch}")
        if resp_branch.status >= 400:
            raise GitHubClientError(f"Failed to get branch {branch} for {repo}: {await resp_branch.text()}")
        branch_info = resp_branch._json or {}
        tree_sha = ((branch_info.get("commit") or {}).get("commit") or {}).get("tree", {}).get("sha")
        if not tree_sha:
            # Fallback: commit.sha then retrieve commit tree
            commit_sha = (branch_info.get("commit") or {}).get("sha")
            if not commit_sha:
                raise GitHubClientError("Cannot resolve tree sha")
            commit_resp = await self._request("GET", f"/repos/{owner}/{name}/git/commits/{commit_sha}")
            if commit_resp.status >= 400:
                raise GitHubClientError(f"Failed to get commit: {await commit_resp.text()}")
            tree_sha = (commit_resp._json or {}).get("tree", {}).get("sha")
            if not tree_sha:
                raise GitHubClientError("Cannot resolve tree sha from commit")

        params = {"recursive": 1} if recursive else None
        tree_resp = await self._request("GET", f"/repos/{owner}/{name}/git/trees/{tree_sha}", params=params)
        if tree_resp.status >= 400:
            raise GitHubClientError(f"Failed to get tree: {await tree_resp.text()}")
        return (tree_resp._json or {}).get("tree", [])

    # Helpers
    @staticmethod
    def _split_repo(repo: str) -> List[str]:
        if "/" not in repo:
            raise ValueError("repo must be in 'owner/name' format")
        return repo.split("/", 1)

    @staticmethod
    def _parse_github_ts(ts: str) -> datetime:
        # GitHub uses ISO 8601, e.g., 2021-01-01T00:00:00Z
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")


__all__ = [
    "GitHubClient",
    "GitHubClientError",
    "GitHubRateLimitError",
    "RetryPolicy",
]


