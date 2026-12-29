import pytest

from app import tools
from app.llm import OfflineMapper
from app.tools import ReviewError, decide, export_csv, export_rows, extract_requirements, map_requirement, validate_mappings

SECTION_IDS = {s["id"] for s in tools.SECTIONS}


def test_only_req_lines_are_requirements():
    text = "Title line\nREQ: The agent keeps notes.\nNot a requirement\n  REQ: Second one."
    assert extract_requirements(text) == ["The agent keeps notes.", "Second one."]


@pytest.mark.parametrize("requirement, label", [
    ("The agent must run in a managed container runtime.", "runtime"),
    ("The agent must call the claims API through a tool gateway.", "gateway"),
    ("The agent must remember the customer's contact channel across sessions.", "memory"),
    ("Users must sign in with an identity provider.", "identity"),
    ("Every decision needs a trace for auditors.", "observability"),
    ("Scoring uses a proprietary model.", "custom"),
])
def test_keyword_rules_pick_the_expected_capability(requirement, label):
    assert OfflineMapper().map(requirement)[0] == label


def test_requirement_with_no_keyword_is_custom_with_reason():
    label, reason = OfflineMapper().map("Each clause finding must cite the clause text.")
    assert label == "custom" and "no AgentCore capability" in reason


def test_every_mapping_cites_a_documentation_section():
    mapping = map_requirement(OfflineMapper(), "D-T", 1, "The agent must call a tool gateway.")
    assert mapping["citation"] in SECTION_IDS and mapping["decision"] == "pending"


def test_validation_flags_a_design_without_requirements():
    assert validate_mappings([], SECTION_IDS) == ["design has no REQ: lines"]


def test_validation_flags_unmapped_and_uncited_rows():
    issues = validate_mappings([{"id": "X-R1", "capability": None, "citation": "DOC-NOPE"}], SECTION_IDS)
    assert any("unmapped" in i for i in issues) and any("citation" in i for i in issues)


def test_architect_accepts_and_decision_is_logged(store, user):
    store.put("mapping", {"id": "T-R1", "design_id": "T", "requirement": "x", "capability": "runtime",
                          "reason": "", "citation": "DOC-RT-1", "decision": "pending", "decided_by": None, "decided_at": None})
    out = decide(store, user("u-architect"), "T-R1", "accept", "fits the runtime boundary")
    assert out["decision"] == "accepted" and out["decided_by"] == "u-architect"
    assert store.list("decision")[-1]["actor"] == "u-architect"


def test_security_reviewer_cannot_decide_a_runtime_mapping(store, user):
    store.put("mapping", {"id": "T-R2", "design_id": "T", "requirement": "x", "capability": "runtime",
                          "reason": "", "citation": "DOC-RT-1", "decision": "pending", "decided_by": None, "decided_at": None})
    with pytest.raises(ReviewError) as err:
        decide(store, user("u-security"), "T-R2", "accept", "")
    assert err.value.status == 403 and store.get("mapping", "T-R2")["decision"] == "pending"


def test_security_reviewer_can_decide_identity_mappings(store, user):
    store.put("mapping", {"id": "T-R3", "design_id": "T", "requirement": "x", "capability": "identity",
                          "reason": "", "citation": "DOC-ID-1", "decision": "pending", "decided_by": None, "decided_at": None})
    assert decide(store, user("u-security"), "T-R3", "reject", "")["decision"] == "rejected"


def test_unknown_user_and_missing_mapping_and_bad_decision(store, user):
    with pytest.raises(ReviewError) as unknown:
        decide(store, None, "T-R3", "accept", "")
    assert unknown.value.status == 401
    with pytest.raises(ReviewError) as missing:
        decide(store, user("u-architect"), "NOPE", "accept", "")
    assert missing.value.status == 404
    store.put("mapping", {"id": "T-R4", "design_id": "T", "requirement": "x", "capability": "gateway",
                          "reason": "", "citation": "DOC-GW-1", "decision": "pending", "decided_by": None, "decided_at": None})
    with pytest.raises(ReviewError) as bad:
        decide(store, user("u-architect"), "T-R4", "maybe", "")
    assert bad.value.status == 422


def test_export_rows_and_csv_have_one_row_per_requirement(agent, store):
    agent.review("D-EXP", "Export test", "REQ: The agent calls a tool gateway.\nREQ: Logs every trace.")
    rows = export_rows(store, "D-EXP")
    assert len(rows) == 2 and {r["capability"] for r in rows} == {"gateway", "observability"}
    assert export_csv(rows).splitlines()[0].startswith("requirement_id,requirement")
