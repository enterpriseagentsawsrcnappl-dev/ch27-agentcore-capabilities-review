"""HTTP API for the AgentCore boundary review. Swagger UI at /docs, OpenAPI at /openapi.json.

Identity comes from the X-User-Id header set by the gateway; the role comes from the user record.
Mappings start pending. Only a reviewer whose role covers the capability can accept or reject one.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from app import mcp_server
from app import tools as review_tools
from app.agent import ReviewAgent, evaluate_reference
from app.config import Settings, get_settings
from app.llm import build_mapper
from app.seed import seed
from app.store import Store, build_store
from app.tools import ReviewError

app = FastAPI(
    title="AgentCore Capability Boundary Review (ch27)",
    version="0.1.0",
    description="Maps each design requirement to an AgentCore capability or to custom code, cites the documentation "
                "section, and records the architect's accept or reject. Synthetic designs only; no AWS calls. "
                "PRD: PRD-CH27-AGENTCORE-CAPABILITIES-REVIEW.",
)


class DesignIn(BaseModel):
    id: str = Field(min_length=2, max_length=40, examples=["D-NEW-01"])
    title: str = Field(min_length=3, max_length=200)
    text: str = Field(min_length=1, max_length=20000, description="Design text; requirements are lines starting with REQ:")


class MappingOut(BaseModel):
    id: str
    design_id: str
    requirement: str
    capability: str
    reason: str
    citation: str
    decision: str
    decided_by: str | None
    decided_at: str | None


class ReviewOut(BaseModel):
    design_id: str
    status: str = Field(description="ready_for_review or needs_review")
    issues: list[str]
    mappings: list[MappingOut]
    trace: list[str]


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(accept|reject)$")
    note: str = Field(default="", max_length=300)


class ExportOut(BaseModel):
    design_id: str
    rows: list[dict[str, Any]]


class AgreementOut(BaseModel):
    designs: int
    requirements: int
    agreeing: int
    agreement: float


class ErrorOut(BaseModel):
    code: str
    message: str


_state: dict[str, Any] = {}


def get_store() -> Store:
    return _state["store"]


def current_user(request: Request) -> dict[str, Any]:
    user_id = request.headers.get("X-User-Id")
    if not user_id:
        raise ReviewError(401, "unauthenticated", "X-User-Id header is required")
    user = get_store().get("user", user_id)
    if user is None:
        raise ReviewError(401, "unauthenticated", "unknown user")
    return user


def require_role(user: dict[str, Any], roles: set[str]) -> None:
    if user["role"] not in roles:
        raise ReviewError(403, "forbidden", f"role {user['role']} cannot perform this action")


@app.on_event("startup")
def startup() -> None:
    settings: Settings = get_settings()
    store = build_store(settings.database_url)
    seed(store)
    agent = ReviewAgent(store, build_mapper(settings))
    _state.update(store=store, agent=agent)
    mcp_server.bind(store, agent)


@app.exception_handler(ReviewError)
async def review_error(request: Request, exc: ReviewError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.message})


@app.get("/health/live", tags=["health"], summary="Liveness probe")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"], summary="Readiness probe")
def ready() -> dict[str, str]:
    return {"status": "ok", "store": "postgres" if get_settings().database_url else "memory"}


@app.get("/v1/designs", tags=["designs"], summary="List reviewed designs", responses={401: {"model": ErrorOut}})
def list_designs(user: dict[str, Any] = Depends(current_user)) -> list[dict[str, Any]]:
    return [{k: d[k] for k in ("id", "title", "status", "requirement_count", "issues")} for d in get_store().list("design")]


@app.post("/v1/designs", response_model=ReviewOut, status_code=201, tags=["designs"],
          summary="Submit a design; the LangGraph workflow maps each requirement and cites documentation",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def submit(body: DesignIn, user: dict[str, Any] = Depends(current_user)) -> ReviewOut:
    require_role(user, {"architect", "platform_lead"})
    review = _state["agent"].review(body.id, body.title, body.text)
    return ReviewOut(design_id=review.design_id, status=review.status, issues=review.issues,
                     mappings=[MappingOut(**m) for m in review.mappings], trace=review.trace)


@app.get("/v1/designs/{design_id}/mappings", response_model=list[MappingOut], tags=["designs"],
         summary="Mappings for one design with citations and decisions",
         responses={401: {"model": ErrorOut}, 404: {"model": ErrorOut}})
def mappings(design_id: str, user: dict[str, Any] = Depends(current_user)) -> list[MappingOut]:
    rows = [m for m in get_store().list("mapping") if m["design_id"] == design_id]
    if not rows:
        raise ReviewError(404, "not_found", "no mappings for this design")
    return [MappingOut(**m) for m in sorted(rows, key=lambda r: r["id"])]


@app.post("/v1/mappings/{mapping_id}/decision", response_model=MappingOut, tags=["decisions"],
          summary="Accept or reject one mapping; the role must cover its capability",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def decide(mapping_id: str, body: DecisionIn, user: dict[str, Any] = Depends(current_user)) -> MappingOut:
    return MappingOut(**review_tools.decide(get_store(), user, mapping_id, body.decision, body.note))


@app.get("/v1/designs/{design_id}/export", response_model=ExportOut, tags=["decisions"],
         summary="The boundary decisions table for one design (JSON rows)",
         responses={401: {"model": ErrorOut}, 404: {"model": ErrorOut}})
def export(design_id: str, format: str = Query(default="json", pattern="^(json|csv)$"),
           user: dict[str, Any] = Depends(current_user)) -> Any:
    rows = review_tools.export_rows(get_store(), design_id)
    if not rows:
        raise ReviewError(404, "not_found", "no mappings for this design")
    if format == "csv":
        return PlainTextResponse(review_tools.export_csv(rows), media_type="text/csv")
    return ExportOut(design_id=design_id, rows=rows)


@app.get("/v1/decisions", tags=["decisions"], summary="The decisions log (every accept or reject)",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def decisions(user: dict[str, Any] = Depends(current_user)) -> list[dict[str, Any]]:
    require_role(user, {"architect", "platform_lead", "security_reviewer"})
    return get_store().list("decision")


@app.post("/v1/reference/evaluate", response_model=AgreementOut, tags=["evaluation"],
          summary="Run the workflow on the 15 reference designs and report agreement with architect labels",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def evaluate(user: dict[str, Any] = Depends(current_user)) -> AgreementOut:
    require_role(user, {"architect", "platform_lead"})
    return AgreementOut(**evaluate_reference(get_store(), _state["agent"]))


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:  # pragma: no cover
    return JSONResponse(status_code=exc.status_code, content={"code": "error", "message": str(exc.detail)})
