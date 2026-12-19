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
- GitHub 401/403/404 now raise explicit errors (expired/invalid credential, rate limit, no access). The MCP tools
  return `Documentation source unavailable: <reason>` instead of an empty list; `get_scope` reports `source` sync
  status and `document_count`. Failed provider fetches are no longer cached as an empty tree.
- Importing structure from a **private** GitHub repo creates section/group nodes as `private` (visibility read from
  the GitHub API, stored in `repo_private`; unknown fails closed to private). Private pages need a token with
  `allow_private`. Re-run "Import navigation structure" to apply to existing nodes.
