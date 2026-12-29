"""MCP server exposing the boundary review tools (Model Context Protocol, official Python SDK / FastMCP).

Run over stdio for an MCP client:  python -m app.mcp_server
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from app import tools as review_tools
from app.agent import ReviewAgent
from app.config import get_settings
from app.llm import build_mapper
from app.store import Store, build_store

mcp = FastMCP("agentcore-capability-review")
_ctx: dict[str, Any] = {}


def bind(store: Store, agent: ReviewAgent) -> None:
    _ctx["store"] = store
    _ctx["agent"] = agent


def _bind_default() -> None:
    if "store" not in _ctx:
        settings = get_settings()
        store = build_store(settings.database_url)
        bind(store, ReviewAgent(store, build_mapper(settings)))


@mcp.tool(name="design.review")
def design_review(design_id: str, title: str, text: str) -> dict[str, Any]:
    """Map a design's REQ: lines to AgentCore capabilities or custom code. Mappings stay pending until an architect decides."""
    _bind_default()
    review = _ctx["agent"].review(design_id, title, text)
    return {"design_id": review.design_id, "status": review.status, "issues": review.issues,
            "mappings": review.mappings}


@mcp.tool(name="mapping.list")
def mapping_list(design_id: str) -> list[dict[str, Any]]:
    """The mappings for one design, with their citations and decisions."""
    _bind_default()
    return [m for m in _ctx["store"].list("mapping") if m["design_id"] == design_id]


@mcp.tool(name="boundary.export")
def boundary_export(design_id: str) -> list[dict[str, Any]]:
    """The boundary decisions table for one design."""
    _bind_default()
    return review_tools.export_rows(_ctx["store"], design_id)


if __name__ == "__main__":
    mcp.run()
