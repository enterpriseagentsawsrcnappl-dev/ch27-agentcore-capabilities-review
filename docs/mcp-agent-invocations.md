# MCP agent invocations

This sequence diagram shows how an MCP client calls the three tools in `app/mcp_server.py`. The `design.review` tool runs the full LangGraph workflow, and the other two tools read stored mappings and the export rows. The server does not expose the decision tool, so no MCP call can accept or reject a mapping.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant M as MCP server (app/mcp_server.py)
    participant RA as ReviewAgent (app/agent.py)
    participant TL as Tools (app/tools.py)
    participant ST as Store (app/store.py)
    C->>M: tool design.review(design_id, title, text)
    M->>M: _bind_default builds store and agent once
    M->>RA: review(design_id, title, text)
    RA->>ST: put design and pending mapping records
    M-->>C: status, issues, pending mappings
    C->>M: tool mapping.list(design_id)
    M->>ST: list mapping records for the design
    M-->>C: mappings with citations and decision state
    C->>M: tool boundary.export(design_id)
    M->>TL: export_rows(store, design_id)
    TL->>ST: read mapping and decision records
    M-->>C: boundary decisions table rows
```
