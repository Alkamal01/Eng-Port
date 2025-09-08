from __future__ import annotations

import json
import logging
import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request

from .webhooks import verify_signature, handle_event, SignatureError
from .port_client import PortClient


logger = logging.getLogger("port_ocean.github.webhook_server")
app = FastAPI()


@app.post("/webhook")
async def webhook(request: Request, x_github_event: str = Header(None), x_hub_signature_256: str = Header(None)):
    payload_bytes = await request.body()
    try:
        verify_signature(x_hub_signature_256, payload_bytes)
    except SignatureError as e:
        raise HTTPException(status_code=401, detail=str(e))

    try:
        event_name = x_github_event
        payload = json.loads(payload_bytes.decode("utf-8"))
        kind, entity = handle_event(event_name, payload)
        async with PortClient() as port:
            await port.upsert_entities(kind, [entity])
        return {"status": "ok"}
    except Exception as e:
        logger.exception("Webhook handling failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))



