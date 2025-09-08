from __future__ import annotations

import asyncio
from typing import Any, Dict, Optional


class AsyncHTTPResponse:
    def __init__(self, status: int, headers: Dict[str, str], text: str, json_data: Any) -> None:
        self.status = status
        self.headers = headers
        self._text = text
        self._json = json_data

    async def text(self) -> str:
        return self._text

    async def json(self) -> Any:
        return self._json


class AsyncHTTPClient:
    """Thin adapter that prefers Ocean's async HTTP client if available, else falls back to aiohttp."""

    def __init__(self, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> None:
        self._headers = headers or {}
        self._timeout = timeout
        self._ocean = None
        self._aiohttp_session = None
        # Try to import Ocean's client
        try:
            from ocean_utils.http import AsyncHttpClient  # type: ignore

            self._ocean = AsyncHttpClient(headers=self._headers, timeout=self._timeout)
        except Exception:
            self._ocean = None

    async def __aenter__(self) -> "AsyncHTTPClient":
        if self._ocean is None and self._aiohttp_session is None:
            import aiohttp

            self._aiohttp_session = aiohttp.ClientSession(headers=self._headers, timeout=aiohttp.ClientTimeout(total=self._timeout))
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[override]
        await self.close()

    async def close(self) -> None:
        if self._ocean is not None:
            # Ocean client may not require explicit close
            return
        if self._aiohttp_session is not None:
            await self._aiohttp_session.close()
            self._aiohttp_session = None

    async def request(self, method: str, url: str, **kwargs: Any) -> AsyncHTTPResponse:
        if self._ocean is not None:
            # Ocean client expected to return status, headers, text/json
            resp = await self._ocean.request(method, url, **kwargs)  # type: ignore[attr-defined]
            # Normalize
            status = getattr(resp, "status", None) or resp["status"]
            headers = getattr(resp, "headers", None) or resp.get("headers", {})
            body_text = getattr(resp, "text", None) or resp.get("text", "")
            body_json = getattr(resp, "json", None) or resp.get("json", None)
            return AsyncHTTPResponse(status, dict(headers), body_text, body_json)

        import aiohttp

        assert self._aiohttp_session is not None
        response = await self._aiohttp_session.request(method, url, **kwargs)
        text = await response.text()
        json_data = None
        try:
            json_data = await response.json()
        except Exception:
            json_data = None
        return AsyncHTTPResponse(response.status, dict(response.headers), text, json_data)



