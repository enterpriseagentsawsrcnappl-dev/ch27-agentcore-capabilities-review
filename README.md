# ch27: AgentCore Capability Boundary Review Tool

An architecture-governance tool. An architect submits a design as text, and each requirement line (`REQ:`) is
mapped to an Amazon Bedrock AgentCore capability (Runtime, Gateway, Memory, Identity, Observability) or to
custom code, with a documentation citation and the reason. Every mapping starts as `pending`. Only an architect
or reviewer accepts or rejects it, and the decision is logged. The export writes the boundary decisions table.

PRD: [PRD-CH27-AGENTCORE-CAPABILITIES-REVIEW](../../../PRDs/PRD-CH27-AGENTCORE-CAPABILITIES-REVIEW.md)

## Architecture

- `app/agent.py`: the review workflow as a LangGraph `StateGraph`:
  `extract -> map -> validate -> ready_for_review | needs_review`. The graph never accepts a mapping. It also
  holds the reference-evaluation run (`evaluate_reference`) that compares the mapper with the architect labels on
  15 reference designs. The graph is used because the PRD has a multi-step workflow and a validation gate.
- `app/tools.py`: plain-Python tools (`extract_requirements`, `map_requirement`, `validate_mappings`, `decide`,
  `export_rows`, `export_csv`). `decide` checks that the caller's role covers the mapping's capability (403 otherwise).
  Nothing in this file decides on its own.
- `app/llm.py`: requirement-to-capability adapter. `OfflineMapper` uses fixed keyword rules and is deterministic
  (default). Requirements with no keyword match are kept in custom code with a reason. `BedrockMapper` asks a Bedrock
  model to choose one label only when `REVIEW_MODEL_PROVIDER=bedrock`. Either way the output is a suggestion.
- `app/tools.py` documentation citations: a fixed list of AgentCore documentation sections (for example `DOC-RT-1`
  Runtime, `DOC-GW-1` Gateway, `DOC-MEM-1` Memory, `DOC-ID-1` Identity, `DOC-OBS-1` Observability).
- `app/store.py`: `MemoryStore` for tests, `PostgresStore` (one `records` table, JSONB) for compose. Kinds: user,
  design, mapping, decision (the decisions log), section.
- `app/mcp_server.py`: MCP server (FastMCP) over the same tools.
- `app/main.py`: FastAPI app. The caller comes from the `X-User-Id` header (401 without it or for an unknown user).

```
architect -> FastAPI (X-User-Id) -> ReviewAgent (LangGraph: extract -> map -> validate)
                                    -> pending mappings (cited) -> architect/reviewer decision -> decisions log
                                    -> export (JSON or CSV)
MCP client -> mcp_server -> same tools (design.review, mapping.list, boundary.export)
```

## Endpoints

| Method | Path | Role | Purpose |
|---|---|---|---|
| GET | `/health/live` | none | Liveness |
| GET | `/health/ready` | none | Readiness, model provider and store in use |
| GET | `/v1/designs` | any known user | List reviewed designs |
| POST | `/v1/designs` | architect | Submit a design; the LangGraph workflow maps each requirement (201) |
| GET | `/v1/designs/{design_id}/mappings` | any known user | Mappings for one design, with citations and decisions |
| POST | `/v1/mappings/{mapping_id}/decision` | role must cover the capability | Accept or reject one mapping (403 otherwise) |
| GET | `/v1/designs/{design_id}/export` | any known user | Boundary decisions table as JSON rows (CSV also available in code) |
| GET | `/v1/decisions` | reviewers | The decisions log (every accept or reject) |
| POST | `/v1/reference/evaluate` | architect | Run the workflow on the 15 reference designs; report agreement with architect labels |

Swagger UI: `/docs`. OpenAPI: `/openapi.json`. Errors use `{"code", "message"}`.

## MCP tools

- `design.review(...)`: map a design's `REQ:` lines; mappings stay pending until an architect decides.
- `mapping.list(design_id)`: mappings with citations and decision state.
- `boundary.export(design_id)`: the boundary decisions table.

## Run with Docker Compose

```
docker compose up --build
curl http://localhost:19027/health/live
open http://localhost:19027/docs
```

Ports: API `19027`, Postgres (pgvector) `25027`. The demo database password is local-only.

## Tests

```
python -m pytest -q tests/unit --cov=app --cov-report=term
```

Measured in this pass: **38 passed**, line coverage **94%** of `app/` (337 statements, 21 missed). The Bedrock
branch is excluded from the target by a `pragma`; the PostgresStore branch is exercised only by the compose check.

Tests cover: only `REQ:` lines count as requirements; keyword rules pick the expected capability; a requirement with
no keyword is custom code with a reason; every mapping cites a documentation section; validation flags a design
with no requirements and any unmapped or uncited row; the architect accepts and the decision is logged; a security
reviewer cannot decide a runtime mapping but can decide an identity mapping; the workflow never accepts on its own;
the export matches the decisions log (JSON and CSV); an unknown design is 404; the decisions log is for reviewers
only; the API (401, role checks, decision must be accept or reject, OpenAPI); and the MCP tool list and calls.

Acceptance criteria covered offline:
- `test_fifteen_reference_designs_agree_with_architects_for_at_least_85_percent`: asserts 15 designs and 60
  requirements, and agreement of at least 85% with the architect labels in the seed data.
- `test_every_mapping_cites_a_documentation_section`
- `test_no_requirement_is_left_unmapped`
- `test_export_matches_the_decisions_log`

## Not exercised

- No test calls AWS. `BedrockMapper` runs only with `REVIEW_MODEL_PROVIDER=bedrock` and AWS credentials.
- The project does not call the AgentCore service. The capability list and the documentation citations are a
  fixed local catalogue (`DOC-*` identifiers), not a live read of AgentCore documentation or the AgentCore APIs.
- The 85% agreement is measured on the 15 reference designs in the seed data, which are synthetic. It is not a
  measurement on the architecture team's real designs.
- AWS deployment (infrastructure as code), dashboards and the runbook (PRD week 2) are not part of this project.
  Amazon S3 and Amazon DynamoDB, named in the PRD, are not used; the store is PostgreSQL.

## Docker check (recorded)

Run on this machine with `docker compose up -d --build`, then `docker compose down`:

- `GET /health/live` returned `{"status":"ok"}` (HTTP 200).
- `POST /v1/designs` as `u-architect` (design `D-DOCK-01`, two `REQ:` lines) returned HTTP 201 with status
  `ready_for_review`, no issues, and two mappings in state `pending`.
- `GET /v1/designs` as `u-architect` returned HTTP 200 listing `D-DOCK-01`.
- `docker compose down` exited 0.
