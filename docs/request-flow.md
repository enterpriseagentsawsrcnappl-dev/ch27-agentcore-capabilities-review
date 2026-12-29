# Request flow

This diagram follows one design submission from the REST API through the LangGraph workflow, the mapper, the store and back as a response. The architect is identified from the `X-User-Id` header and must have the architect role. Every mapping is returned as `pending` with a citation, and a later reviewer decision is a separate request.

```mermaid
sequenceDiagram
    participant AR as Architect
    participant API as FastAPI (app/main.py)
    participant RA as ReviewAgent (app/agent.py)
    participant MP as Mapper (app/llm.py)
    participant TL as Tools (app/tools.py)
    participant ST as Store (app/store.py)
    AR->>API: POST /v1/designs with X-User-Id and design text
    API->>API: current_user and architect role check
    API->>RA: review(design_id, title, text)
    RA->>TL: extract_requirements (REQ: lines)
    RA->>MP: map each requirement to a capability or custom code
    RA->>TL: validate_mappings (unmapped or uncited rows)
    RA->>ST: put design and pending mapping records
    RA-->>API: Review with status ready_for_review or needs_review
    API-->>AR: 201 ReviewOut JSON with pending mappings
```
