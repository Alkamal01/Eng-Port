from __future__ import annotations

import os
from typing import Any, Dict, List

import aiohttp


class PortClient:
    def __init__(self, base_url: str | None = None, token: str | None = None) -> None:
        self.base_url = (base_url or os.getenv("PORT_API_URL") or "https://api.getport.io").rstrip("/")
        self.token = token or os.getenv("PORT_API_TOKEN")
        self.org_id = os.getenv("PORT_ORG_ID")
        self._session: aiohttp.ClientSession | None = None

    async def __aenter__(self) -> "PortClient":
        token = (self.token or "").strip()
        # Accept either a raw JWT or a value already prefixed with "Bearer "
        if token.lower().startswith("bearer "):
            auth_header = token
        else:
            auth_header = f"Bearer {token}"
        headers = {"Authorization": auth_header, "Content-Type": "application/json"}
        if self.org_id:
            headers["x-port-org-id"] = self.org_id
        timeout = aiohttp.ClientTimeout(total=30)
        self._session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:  # type: ignore[override]
        await self.close()

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None

    async def upsert_entities(self, kind: str, entities: List[Dict[str, Any]]) -> None:
        if not entities:
            return
        assert self._session is not None
        # Port bulk upsert is via entities?upsert=true
        url = f"{self.base_url}/v1/blueprints/{kind}/entities?upsert=true"
        payload = {"entities": entities}
        async with self._session.post(url, json=payload) as resp:
            if resp.status >= 400:
                text = await resp.text()
                raise RuntimeError(f"Port upsert failed {resp.status}: {text}")



