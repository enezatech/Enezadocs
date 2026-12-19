---
menu name: MCP agent hardening
position: 30
---

# MCP agent hardening

- `MCPServer.scope_path` snapshot (migration 0016) keeps scoped servers fail-closed after structure re-imports.
- Tolerant path resolution with "did you mean" suggestions.
- `search_docs` returns `heading`/`snippet`, clamps `limit`, supports `path_prefix`.
- New `list_documents` tool, server `instructions`, read-only tool annotations.
- Auth failures are logged (token prefix only) with clearer 404 text.
