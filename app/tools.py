"""Tools for the boundary review: extract requirements, map them, validate, decide, export.

Plain Python; the LangGraph workflow in agent.py, the REST API and the MCP server all call these.
Decisions are recorded by the architect or reviewer who makes them; nothing in this file decides on its own.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime
from typing import Any

from app.llm import CUSTOM, Mapper
from app.store import Store

REQ_PREFIX = "REQ:"
ROLE_SCOPES = {
    "architect": {"runtime", "gateway", "memory", "identity", "observability", CUSTOM},
    "platform_lead": {"runtime", "gateway", "memory", "identity", "observability", CUSTOM},
    "security_reviewer": {"identity"},
}
SECTIONS = [
    {"id": "DOC-RT-1", "capability": "runtime", "title": "AgentCore Runtime: hosting and session isolation"},
    {"id": "DOC-GW-1", "capability": "gateway", "title": "AgentCore Gateway: tool connectivity and MCP targets"},
    {"id": "DOC-MEM-1", "capability": "memory", "title": "AgentCore Memory: short-term and long-term memory"},
    {"id": "DOC-ID-1", "capability": "identity", "title": "AgentCore Identity: inbound and outbound authentication"},
    {"id": "DOC-OBS-1", "capability": "observability", "title": "AgentCore Observability: traces, metrics and logs"},
    {"id": "DOC-BND-1", "capability": CUSTOM, "title": "Boundary guidance: requirements that stay in custom code"},
]
SECTION_BY_CAPABILITY = {s["capability"]: s["id"] for s in SECTIONS}


class ReviewError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def utcnow() -> datetime:
    return datetime.now(UTC)


def extract_requirements(design_text: str) -> list[str]:
    """Each line that starts with REQ: is one requirement, in document order."""
    return [line.split(REQ_PREFIX, 1)[1].strip() for line in design_text.splitlines()
            if line.strip().startswith(REQ_PREFIX)]


def map_requirement(mapper: Mapper, design_id: str, index: int, requirement: str) -> dict[str, Any]:
    capability, reason = mapper.map(requirement)
    return {"id": f"{design_id}-R{index}", "design_id": design_id, "requirement": requirement,
            "capability": capability, "reason": reason, "citation": SECTION_BY_CAPABILITY[capability],
            "decision": "pending", "decided_by": None, "decided_at": None}


def validate_mappings(mappings: list[dict[str, Any]], section_ids: set[str]) -> list[str]:
    """Issues that send the design back to its author: no requirements, unmapped rows, or uncited rows."""
    if not mappings:
        return ["design has no REQ: lines"]
    issues = []
    for m in mappings:
        if not m.get("capability"):
            issues.append(f"{m['id']} is unmapped")
        if m.get("citation") not in section_ids:
            issues.append(f"{m['id']} has no documentation citation")
    return issues


def decide(store: Store, user: dict[str, Any] | None, mapping_id: str, decision: str, note: str) -> dict[str, Any]:
    """A reviewer accepts or rejects one mapping. The role must cover the mapping's capability; otherwise denied."""
    if user is None:
        raise ReviewError(401, "unauthenticated", "unknown user")
    mapping = store.get("mapping", mapping_id)
    if mapping is None:
        raise ReviewError(404, "not_found", "mapping not found")
    if decision not in {"accept", "reject"}:
        raise ReviewError(422, "invalid_decision", "decision must be accept or reject")
    if mapping["capability"] not in ROLE_SCOPES.get(user["role"], set()):
        raise ReviewError(403, "forbidden", f"role {user['role']} cannot decide {mapping['capability']} mappings")
    now = utcnow().isoformat()
    verdict = "accepted" if decision == "accept" else "rejected"
    mapping.update(decision=verdict, decided_by=user["id"], decided_at=now)
    store.put("mapping", mapping)
    store.put("decision", {"mapping_id": mapping_id, "design_id": mapping["design_id"], "decision": verdict,
                           "actor": user["id"], "note": note[:300], "at": now})
    return mapping


def export_rows(store: Store, design_id: str) -> list[dict[str, Any]]:
    """The boundary decisions table, one row per requirement, taken from the mappings."""
    rows = [m for m in store.list("mapping") if m["design_id"] == design_id]
    return [{"requirement_id": m["id"], "requirement": m["requirement"], "capability": m["capability"],
             "citation": m["citation"], "decision": m["decision"], "decided_by": m["decided_by"] or ""}
            for m in sorted(rows, key=lambda r: r["id"])]


def export_csv(rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=["requirement_id", "requirement", "capability", "citation", "decision", "decided_by"])
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()
