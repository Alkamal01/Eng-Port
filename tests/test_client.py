import asyncio
import json
from datetime import datetime, timedelta

import pytest

from src.client import GitHubClient


pytestmark = pytest.mark.asyncio


async def test_list_repos_mocked(aiohttp_server):
    from aiohttp import web

    async def handler(request):
        return web.json_response([{"id": 1, "name": "demo"}])

    app = web.Application()
    app.router.add_get("/users/acme/repos", handler)
    server = await aiohttp_server(app)

    async with GitHubClient(base_url=str(server.make_url(""))) as client:
        repos = await client.list_repos("acme")
        assert repos and repos[0]["name"] == "demo"


