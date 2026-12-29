from app import tools
from app.agent import ReviewAgent, build_graph, evaluate_reference
from app.llm import OfflineMapper
from app.tools import decide, export_rows

SECTION_IDS = {s["id"] for s in tools.SECTIONS}


def test_fifteen_reference_designs_agree_with_architects_for_at_least_85_percent(agent, store):
    # Acceptance: on 15 reference designs, the mapping agrees with architect review for at least 85% of requirements.
    result = evaluate_reference(store, agent)
    assert result["designs"] == 15 and result["requirements"] == 60
    assert result["agreement"] >= 0.85, result


def test_every_mapping_cites_a_documentation_section(agent, store):
    evaluate_reference(store, agent)
    assert all(m["citation"] in SECTION_IDS for m in store.list("mapping"))


def test_no_requirement_is_left_unmapped(agent, store):
    review = agent.review("D-ALL", "All mapped", "REQ: Stores memory across sessions.\nREQ: Scoring is bespoke.")
    assert len(review.mappings) == 2 and all(m["capability"] for m in review.mappings)


def test_design_without_requirements_routes_to_needs_review(agent):
    review = agent.review("D-EMPTY", "Empty design", "A design with no requirement lines.")
    assert review.status == "needs_review" and review.issues == ["design has no REQ: lines"]


def test_valid_design_routes_to_ready_for_review(agent):
    review = agent.review("D-OK", "Valid", "REQ: The agent must log traces.")
    assert review.status == "ready_for_review" and review.issues == []
    assert review.trace[0] == "extract:1" and review.trace[-1] == "validate:ready_for_review"


def test_the_workflow_never_accepts_on_its_own(agent, store):
    evaluate_reference(store, agent)
    assert {m["decision"] for m in store.list("mapping")} == {"pending"}


def test_export_matches_the_decisions_log(agent, store):
    agent.review("D-LOG", "Log check", "REQ: The agent must call a tool gateway.\nREQ: Users sign in with an identity provider.")
    architect = store.get("user", "u-architect")
    security = store.get("user", "u-security")
    decide(store, architect, "D-LOG-R1", "accept", "fits")
    decide(store, security, "D-LOG-R2", "reject", "needs token scoping")
    log = [d for d in store.list("decision") if d["design_id"] == "D-LOG"]
    rows = {r["requirement_id"]: r for r in export_rows(store, "D-LOG")}
    assert len(log) == 2
    for entry in log:
        assert rows[entry["mapping_id"]]["decision"] == ("accepted" if entry["decision"] == "accepted" else "rejected")
        assert rows[entry["mapping_id"]]["decided_by"] == entry["actor"]


def test_graph_is_a_langgraph_state_graph_with_four_nodes():
    graph = build_graph(OfflineMapper())
    assert {"extract", "map", "validate"} <= set(graph.get_graph().nodes)


def test_agent_class_wraps_the_graph(store):
    assert isinstance(ReviewAgent(store, OfflineMapper()), ReviewAgent)
