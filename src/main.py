from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

from .client import GitHubClient
from .ingestor import Ingestor
from .port_client import PortClient
from .config import FilterConfig


logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


async def main() -> None:
    org = os.getenv("GITHUB_ORG", "octocat")
    async with GitHubClient() as client:
        ingestor = Ingestor(client)
        filters = FilterConfig.load_from_env()
        data: dict[str, list[dict[str, Any]]] = await ingestor.ingest_all(org, filters=filters)
        # Allow blueprint id overrides via env to match existing Port blueprints
        kind_override = {
            "Repository": os.getenv("PORT_BP_REPOSITORY", "Repository"),
            "PullRequest": os.getenv("PORT_BP_PULLREQUEST", "PullRequest"),
            "Issue": os.getenv("PORT_BP_ISSUE", "Issue"),
            "File": os.getenv("PORT_BP_FILE", "File"),
        }

        async with PortClient() as port:
            for kind, items in data.items():
                target_kind = kind_override.get(kind, kind)
                await port.upsert_entities(target_kind, items)
                logging.info("Upserted %s: %d", kind, len(items))


if __name__ == "__main__":
    asyncio.run(main())


