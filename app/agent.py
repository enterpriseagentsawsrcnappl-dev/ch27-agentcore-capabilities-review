"""Boundary review workflow as a LangGraph StateGraph (the flow has a multi-step workflow and a validation gate).

extract -> map -> validate -> ready_for_review | needs_review. Every mapping starts as "pending": the graph never
accepts anything. Architects accept or reject through tools.decide, which records who decided.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.llm import Mapper
from app.store import Store
from app.tools import SECTIONS, extract_requirements, map_requirement, utcnow, validate_mappings


class ReviewState(TypedDict, total=False):
    design_id: str
    text: str
    requirements: list[str]
    mappings: list[dict[str, Any]]
    issues: list[str]
    status: str
    trace: list[str]


def build_graph(mapper: Mapper):
    section_ids = {s["id"] for s in SECTIONS}

    def extract(state: ReviewState) -> dict[str, Any]:
        reqs = extract_requirements(state["text"])
        return {"requirements": reqs, "trace": [*state.get("trace", []), f"extract:{len(reqs)}"]}

    def map_all(state: ReviewState) -> dict[str, Any]:
        mappings = [map_requirement(mapper, state["design_id"], i, r) for i, r in enumerate(state["requirements"], 1)]
        return {"mappings": mappings, "trace": [*state.get("trace", []), f"map:{len(mappings)}"]}

    def validate(state: ReviewState) -> dict[str, Any]:
        issues = validate_mappings(state["mappings"], section_ids)
        status = "needs_review" if issues else "ready_for_review"
        return {"issues": issues, "status": status, "trace": [*state.get("trace", []), f"validate:{status}"]}

    def route(state: ReviewState) -> str:
        return state["status"]

    graph = StateGraph(ReviewState)
    graph.add_node("extract", extract)
    graph.add_node("map", map_all)
    graph.add_node("validate", validate)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "map")
    graph.add_edge("map", "validate")
    graph.add_conditional_edges("validate", route, {"ready_for_review": END, "needs_review": END})
    return graph.compile()


@dataclass
class Review:
    design_id: str
    status: str
    issues: list[str]
    mappings: list[dict[str, Any]]
    trace: list[str] = field(default_factory=list)


class ReviewAgent:
    def __init__(self, store: Store, mapper: Mapper) -> None:
        self._store = store
        self._graph = build_graph(mapper)

    def review(self, design_id: str, title: str, text: str) -> Review:
        state = self._graph.invoke({"design_id": design_id, "text": text, "trace": []})
        self._store.put("design", {"id": design_id, "title": title, "status": state["status"],
                                   "issues": state["issues"], "requirement_count": len(state["mappings"]),
                                   "reviewed_at": utcnow().isoformat(), "text": text})
        for mapping in state["mappings"]:
            self._store.put("mapping", mapping)
        return Review(design_id, state["status"], state["issues"], state["mappings"], state["trace"])


def evaluate_reference(store: Store, agent: ReviewAgent) -> dict[str, Any]:
    """Run the workflow on the 15 reference designs and compare each mapping with the architect's label."""
    total = agree = 0
    designs = store.list("reference")
    for ref in designs:
        review = agent.review(ref["id"], ref["title"], ref["text"])
        for mapping, label in zip(review.mappings, ref["labels"]):
            total += 1
            agree += mapping["capability"] == label
    return {"designs": len(designs), "requirements": total, "agreeing": agree,
            "agreement": round(agree / total, 3) if total else 0.0}
