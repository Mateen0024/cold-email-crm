"""FastAPI app (stub). Endpoints grow with the roadmap in README.md."""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .agent.graph import build_graph, make_llm
from .config import Settings

settings = Settings.from_env()
app = FastAPI(title="Cold Email CRM", version="0.1.0")


class DraftRequest(BaseModel):
    name: str
    company: str
    email: str
    website: str
    offer: str


@app.get("/health")
def health() -> dict:
    return {"ok": True, "send_enabled": settings.send_enabled}


@app.post("/drafts")
def create_draft(req: DraftRequest) -> dict:
    """Research the lead's website and return a draft for the owner to approve. Sends nothing."""
    graph = build_graph(make_llm(settings.llm_provider, settings.llm_model))
    out = graph.invoke({"lead": req.model_dump(exclude={"offer"}), "offer": req.offer})
    return {k: out.get(k) for k in ("subject", "body", "facts", "issues")}
