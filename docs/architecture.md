# Architecture

This diagram shows the components of the AgentCore capability boundary review tool and how they relate. The FastAPI app and the MCP server both call the same `ReviewAgent`, which runs a LangGraph workflow and writes pending mappings to the store. Nothing is accepted by the agent; the decision is made by a reviewer through the tools module. The store is PostgreSQL records, and the AgentCore capabilities and documentation sections are a fixed local catalogue.

```mermaid
flowchart LR
    AR["Architect or reviewer"] --> API["FastAPI app (app/main.py)"]
    MC["MCP client"] --> MCP["MCP server (app/mcp_server.py)"]
    API --> RA["ReviewAgent (app/agent.py)"]
    MCP --> RA
    RA --> LG["LangGraph StateGraph: extract, map, validate"]
    LG --> TL["Tools (app/tools.py)"]
    API --> TL
    MCP --> TL
    LG --> MP["Mapper (app/llm.py)"]
    MP -.-> BM["BedrockMapper, optional Amazon Bedrock"]
    TL --> CAT["Fixed AgentCore capability and DOC section catalogue"]
    TL --> ST["Store (app/store.py)"]
    ST --> PG[("PostgreSQL records: user, design, mapping, decision, section")]
```
