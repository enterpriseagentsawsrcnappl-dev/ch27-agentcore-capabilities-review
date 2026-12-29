import pytest
from fastapi.testclient import TestClient

from app import main
from app.agent import ReviewAgent
from app.llm import OfflineMapper
from app.seed import seed
from app.store import MemoryStore


@pytest.fixture
def client():
    store = MemoryStore()
    seed(store)
    main._state.update(store=store, agent=ReviewAgent(store, OfflineMapper()))
    return TestClient(main.app)


def h(uid):
    return {"X-User-Id": uid}


DESIGN = {"id": "D-API-1", "title": "API design", "text": "REQ: The agent must call a tool gateway.\nREQ: Users sign in with an identity provider."}


def test_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}


def test_missing_identity_is_unauthenticated(client):
    assert client.get("/v1/designs").status_code == 401


def test_security_reviewer_cannot_submit_designs(client):
    assert client.post("/v1/designs", json=DESIGN, headers=h("u-security")).status_code == 403


def test_architect_submits_and_gets_pending_mappings(client):
    r = client.post("/v1/designs", json=DESIGN, headers=h("u-architect"))
    body = r.json()
    assert r.status_code == 201 and body["status"] == "ready_for_review"
    assert {m["capability"] for m in body["mappings"]} == {"gateway", "identity"}
    assert all(m["decision"] == "pending" for m in body["mappings"])


def test_security_reviewer_decides_identity_but_not_gateway(client):
    client.post("/v1/designs", json=DESIGN, headers=h("u-architect"))
    maps = client.get("/v1/designs/D-API-1/mappings", headers=h("u-architect")).json()
    gateway = next(m for m in maps if m["capability"] == "gateway")
    identity = next(m for m in maps if m["capability"] == "identity")
    assert client.post(f"/v1/mappings/{gateway['id']}/decision", json={"decision": "accept"}, headers=h("u-security")).status_code == 403
    r = client.post(f"/v1/mappings/{identity['id']}/decision", json={"decision": "accept", "note": "ok"}, headers=h("u-security"))
    assert r.status_code == 200 and r.json()["decision"] == "accepted"


def test_decision_must_be_accept_or_reject(client):
    client.post("/v1/designs", json=DESIGN, headers=h("u-architect"))
    mapping_id = client.get("/v1/designs/D-API-1/mappings", headers=h("u-architect")).json()[0]["id"]
    assert client.post(f"/v1/mappings/{mapping_id}/decision", json={"decision": "maybe"}, headers=h("u-architect")).status_code == 422


def test_export_as_json_and_csv(client):
    client.post("/v1/designs", json=DESIGN, headers=h("u-architect"))
    assert len(client.get("/v1/designs/D-API-1/export", headers=h("u-architect")).json()["rows"]) == 2
    csv_text = client.get("/v1/designs/D-API-1/export?format=csv", headers=h("u-architect")).text
    assert csv_text.startswith("requirement_id,")


def test_export_for_unknown_design_is_404(client):
    assert client.get("/v1/designs/NOPE/export", headers=h("u-architect")).status_code == 404


def test_decisions_log_is_visible_to_reviewers_only(client):
    assert client.get("/v1/decisions", headers=h("u-architect")).status_code == 200
    assert client.get("/v1/decisions", headers=h("u-nobody")).status_code == 401


def test_reference_evaluation_reports_agreement(client):
    body = client.post("/v1/reference/evaluate", headers=h("u-architect")).json()
    assert body["designs"] == 15 and body["agreement"] >= 0.85


def test_openapi_documents_every_route(client):
    spec = client.get("/openapi.json").json()
    for path in ("/v1/designs", "/v1/designs/{design_id}/mappings", "/v1/mappings/{mapping_id}/decision",
                 "/v1/designs/{design_id}/export", "/v1/decisions", "/v1/reference/evaluate"):
        assert path in spec["paths"]
        assert all("summary" in op and "tags" in op for op in spec["paths"][path].values())
