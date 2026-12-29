# Agentic flow

This state diagram shows the LangGraph workflow built by `build_graph` in `app/agent.py`. It runs extract, map and validate once in a fixed order, then ends in one of two states. The graph never accepts a mapping; acceptance is a separate reviewer decision made through `decide`.

```mermaid
stateDiagram-v2
    [*] --> extract
    extract --> map: requirements from REQ lines
    map --> validate: one pending mapping per requirement
    validate --> ready_for_review: no issues
    validate --> needs_review: issues found
    ready_for_review --> [*]
    needs_review --> [*]
```
