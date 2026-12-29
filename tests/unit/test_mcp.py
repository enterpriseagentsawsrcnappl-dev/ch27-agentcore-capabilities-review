import asyncio

import pytest

from app import mcp_server
from app.agent import ReviewAgent
from app.llm import OfflineMapper
from app.seed import seed
from app.store import MemoryStore


@pytest.fixture(autouse=True)
def bound():
    store = MemoryStore()
    seed(store)
    mcp_server.bind(store, ReviewAgent(store, OfflineMapper()))


def test_mcp_server_exposes_the_three_review_tools():
    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert names == {"design.review", "mapping.list", "boundary.export"}


def test_mcp_design_review_returns_pending_mappings():
    result = asyncio.run(mcp_server.mcp.call_tool("design.review", {
        "design_id": "D-MCP", "title": "MCP", "text": "REQ: The agent remembers preferences across sessions."}))
    assert "ready_for_review" in str(result) and "memory" in str(result)
