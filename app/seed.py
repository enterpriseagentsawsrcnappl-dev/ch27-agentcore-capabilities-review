"""Demo data: synthetic users and 15 synthetic design documents with architect reference labels.

REFERENCE holds the architect's label for each requirement. The labels were written for this exercise
(they stand in for an architect review); they are not a real review by a practising architect.
"""

from __future__ import annotations

from app.store import Store
from app.tools import SECTIONS

USERS = [
    {"id": "u-architect", "name": "Demo Architect", "role": "architect"},
    {"id": "u-platform-lead", "name": "Demo Platform Lead", "role": "platform_lead"},
    {"id": "u-security", "name": "Demo Security Reviewer", "role": "security_reviewer"},
]

# (design id, title, [(requirement, architect label)])
REFERENCE = [
    ("D01", "Claims chatbot", [
        ("The agent must run in a managed container runtime that scales to zero between sessions.", "runtime"),
        ("The agent must call the claims API through a managed tool gateway.", "gateway"),
        ("The agent must remember the customer's preferred contact channel across sessions.", "memory"),
        ("Customers must sign in with their existing identity provider before any claim data is shown.", "identity")]),
    ("D02", "Fleet telemetry assistant", [
        ("Each agent trace must show every tool call with latency.", "observability"),
        ("Engineers need dashboards with alerts when error rates rise.", "observability"),
        ("The platform must keep the telemetry model in a bespoke scoring engine.", "custom"),
        ("The agent must hold conversation context for a shift handover.", "memory")]),
    ("D03", "Procurement approvals", [
        ("Purchase approvals above 10,000 must go to a human approval queue with an audit note.", "custom"),
        ("The agent must use an OAuth token issued to the buyer, never a shared password.", "identity"),
        ("Supplier lookups go through the procurement API using MCP tool targets.", "gateway"),
        ("The agent must scale to handle month-end peaks without manual deployment.", "runtime")]),
    ("D04", "Clinic triage support", [
        ("Clinical scoring uses a proprietary triage model maintained by the clinic.", "custom"),
        ("The agent must recall the patient's previous questions within the same episode.", "memory"),
        ("Every decision needs a trace that a clinician can audit.", "observability"),
        ("Access requires clinician login with multi-factor authentication.", "identity")]),
    ("D05", "Warehouse robot tasking", [
        ("Robot task agents run in an isolated runtime per site.", "runtime"),
        ("Task dispatch calls the warehouse management system through an API gateway.", "gateway"),
        ("Route optimisation uses a custom solver written in-house.", "custom"),
        ("Operators see logs and metrics of each robot session.", "observability")]),
    ("D06", "Legal contract review", [
        ("Each clause finding must cite the clause text and the policy used.", "custom"),
        ("Lawyers' matter history must persist across weeks of work.", "memory"),
        ("The document store is reached through a tool gateway that enforces matter permissions.", "gateway"),
        ("Only the matter's lawyers may view its documents, checked on every call.", "identity")]),
    ("D07", "Grid maintenance planner", [
        ("The planner must run on a serverless runtime triggered each morning.", "runtime"),
        ("Crew assignments are written to the scheduling system via a tool connector.", "gateway"),
        ("The agent must keep yesterday's outage notes available to today's shift.", "memory"),
        ("Each plan change is logged with the operator who approved it.", "observability")]),
    ("D08", "Customer onboarding (KYC)", [
        ("Identity documents are verified by a custom model that the bank owns.", "custom"),
        ("The agent calls the sanctions screening API through a managed gateway.", "gateway"),
        ("Customer answers must be remembered for the whole onboarding journey.", "memory"),
        ("Every screening decision is traced and kept for five years.", "observability")]),
    ("D09", "Insurance claim status", [
        ("Status queries run in a runtime that handles 10,000 requests per minute.", "runtime"),
        ("Claimants authenticate with a token before status is shown.", "identity"),
        ("The agent may use the claims tool gateway but never writes claim records.", "gateway"),
        ("Fraud scoring stays in the existing bespoke model service.", "custom")]),
    ("D10", "Media moderation", [
        ("Moderation runs on a managed runtime close to the upload region.", "runtime"),
        ("Flagged items are sent to a human review queue owned by the trust team.", "custom"),
        ("Moderators must see traces of each automated decision.", "observability"),
        ("The agent remembers repeat offenders across days.", "memory")]),
    ("D11", "Research library assistant", [
        ("Searches go through a gateway to the library's catalogue tools.", "gateway"),
        ("Users keep a personal reading history.", "memory"),
        ("Access to licensed articles uses institutional identity federation.", "identity"),
        ("Citation formatting follows the publisher's custom style rules.", "custom")]),
    ("D12", "Retail pricing advisor", [
        ("Price suggestions use a proprietary elasticity model from the pricing team.", "custom"),
        ("The advisor runs on a container runtime with blue-green deployment.", "runtime"),
        ("Store managers' preferences are remembered between sessions.", "memory"),
        ("Pricing changes are monitored with dashboards and alerts.", "observability")]),
    ("D13", "HR policy assistant", [
        ("Employees sign in through single sign-on before asking questions.", "identity"),
        ("Answers come from HR policy documents through the knowledge gateway.", "gateway"),
        ("The assistant must recall the employee's open cases between sessions.", "memory"),
        ("Escalations go to HR advisers through a manual case workflow.", "custom")]),
    ("D14", "Smart building operations", [
        ("Device commands are sent through the building management tool gateway.", "gateway"),
        ("Each command session is isolated in its own runtime.", "runtime"),
        ("Facility staff see metrics and logs for every device.", "observability"),
        ("Occupancy forecasts use a bespoke neural model trained in-house.", "custom")]),
    ("D15", "Travel booking agents", [
        ("Booking agents must hold tokens scoped to a single traveller.", "identity"),
        ("The agent remembers past trip preferences for each traveller.", "memory"),
        ("Flight search is a tool call through the airline gateway.", "gateway"),
        ("Fare rules are evaluated by the existing custom pricing service.", "custom")]),
]


def design_text(design_id: str, title: str, requirements: list[tuple[str, str]]) -> str:
    lines = [f"Design {design_id}: {title}", "Synthetic design document for the boundary review exercise."]
    lines += [f"REQ: {text}" for text, _label in requirements]
    return "\n".join(lines)


def seed(store: Store) -> None:
    if store.list("user"):
        return
    for user in USERS:
        store.put("user", user)
    for section in SECTIONS:
        store.put("section", section)
    for design_id, title, requirements in REFERENCE:
        store.put("reference", {"id": design_id, "title": title, "text": design_text(design_id, title, requirements),
                                "labels": [label for _text, label in requirements]})
