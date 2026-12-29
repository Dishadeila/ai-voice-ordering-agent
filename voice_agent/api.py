"""FastAPI service for the voice ordering agent.

Run:  uvicorn voice_agent.api:app --reload
Sessions are kept in memory for the demo; production stores dialogue state
in DynamoDB keyed by call/distributor id.
"""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .core import Catalog, VoiceOrderingAgent, generate_catalog

catalog = Catalog(generate_catalog(5000))
sessions: dict[str, VoiceOrderingAgent] = {}
app = FastAPI(title="AI Voice Ordering Agent", version="1.0.0")


class UtteranceRequest(BaseModel):
    session_id: str
    distributor_id: str = "DIST-1001"
    utterance: str  # transcript from Amazon Transcribe in production


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "catalog_skus": len(catalog.products)}


@app.get("/catalog/search")
def search(q: str, limit: int = 5) -> dict:
    return {"results": [{"sku": p.sku, "name": p.name, "category": p.category,
                          "price": p.price, "stock": p.stock}
                         for p in catalog.search(q, limit=limit)]}


@app.post("/dialogue")
def dialogue(req: UtteranceRequest) -> dict:
    agent = sessions.setdefault(
        req.session_id, VoiceOrderingAgent(catalog, req.distributor_id))
    reply = agent.handle(req.utterance)
    return {"reply": reply.text, "state": reply.state.value,
            "order": ({"order_id": reply.order.order_id,
                       "total": reply.order.total,
                       "status": reply.order.status}
                      if reply.order else None)}
