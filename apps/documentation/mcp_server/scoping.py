from __future__ import annotations

import dataclasses
import difflib
from typing import Optional

from documentation.services.base import NavigationNode
from documentation.services.documentation import DocumentationService
from documentation.services.navigation import flatten
from documentation.services.search import add_snippets, has_index, query_documents, scan_documents

MAX_SEARCH_LIMIT = 50


@dataclasses.dataclass
class Scope:
    server: object
    site: object
    section: Optional[object]
    group: Optional[object]
    allow_private: bool
    prefix: str


def scope_for(token) -> Scope:
    """Build a :class:`Scope` from an ``MCPToken`` and the server it belongs to."""
    server = token.server
    prefix = ""
    if server.group_id is not None:
        prefix = (server.group.path or "").strip("/")
    elif server.section_id is not None:
        prefix = (server.section.path or "").strip("/")
    else:
        # Section/group nodes are SET_NULL on delete; the snapshot keeps the
        # server from silently widening to the whole site.
        prefix = (getattr(server, "scope_path", "") or "").strip("/")
    return Scope(
        server=server,
        site=server.site,
        section=server.section,
        group=server.group,
        allow_private=bool(token.allow_private),
        prefix=prefix,
    )


def in_scope(path: str, prefix: str) -> bool:
    """Return True when ``path`` lives inside the scope's folder prefix."""
    prefix = (prefix or "").strip("/")
    if not prefix:
        return True
    path = (path or "").strip("/")
    return path == prefix or path.startswith(prefix + "/")


def filter_tree(nodes: list[NavigationNode], prefix: str) -> list[NavigationNode]:
    """Return a NEW tree containing only in-scope documents.

    Folder nodes that end up with no children are dropped. Input nodes are
    never mutated.
    """
    out: list[NavigationNode] = []
    for node in nodes:
        if node.type == "document":
            if in_scope(node.path, prefix):
                out.append(node)
            continue
        children = filter_tree(node.children, prefix)
        if children:
            out.append(dataclasses.replace(node, children=children))
    return out


def _node_summary(node) -> Optional[dict]:
    if node is None:
        return None
    return {
        "id": node.pk,
        "title": node.title,
        "path": node.path,
        "type": node.type,
    }


class ScopedDocumentation:
    """Read-only documentation access restricted to a token's scope."""

    def __init__(self, scope: Scope):
        self.scope = scope
        self.service = DocumentationService(
            scope.site,
            authenticated=scope.allow_private,
        )

    def paths(self) -> list[str]:
        return [
            node.path
            for node in flatten(self.service.tree())
            if in_scope(node.path, self.scope.prefix)
        ]

    def allowed_paths(self) -> set[str]:
        return set(self.paths())

    def tree(self) -> list[NavigationNode]:
        return filter_tree(self.service.tree(), self.scope.prefix)

    def search(self, query: str, limit: int = 20, path_prefix: str = "") -> list[dict]:
        try:
            limit = int(limit)
        except (TypeError, ValueError):
            limit = 20
        limit = max(1, min(limit, MAX_SEARCH_LIMIT))
        allowed = self.allowed_paths()
        sub = (path_prefix or "").strip("/")
        if sub:
            allowed = {path for path in allowed if in_scope(path, sub)}
        results = query_documents(
            self.scope.site.source,
            query,
            allowed_paths=allowed,
        )
        if not results and allowed and not has_index(self.scope.site.source):
            # Search index not built yet: scan the readable pages directly.
            results = scan_documents(self.service, allowed, query)
        results = results[:limit]
        return add_snippets(self.scope.site.source, results, query)

    def list_documents(self, prefix: str = "") -> list[dict]:
        sub = (prefix or "").strip("/")
        out = []
        for node in flatten(self.tree()):
            if node.type == "document" and in_scope(node.path, self.scope.prefix):
                if not sub or in_scope(node.path, sub):
                    out.append({"title": node.title, "path": node.path})
        return out

    def resolve(self, path: str) -> Optional[str]:
        """Map a loosely written path to an in-scope document path, or ``None``."""
        text = (path or "").strip()
        if text.lower().startswith("docs://"):
            text = text[7:]
        text = text.strip().strip("/")
        if text.lower().endswith(".md"):
            text = text[:-3]
        if not text:
            return None
        allowed = self.allowed_paths()
        if text in allowed:
            return text
        mapped = self.service.resolve_url_path(text)
        if mapped in allowed:
            return mapped
        lowered = text.lower()
        for candidate in sorted(allowed):
            if candidate.lower() == lowered:
                return candidate
        return None

    def suggest(self, path: str, count: int = 5) -> list[str]:
        text = (path or "").strip().strip("/").lower()
        if text.endswith(".md"):
            text = text[:-3]
        lowered = {p.lower(): p for p in self.allowed_paths()}
        close = difflib.get_close_matches(text, list(lowered), n=count, cutoff=0.4)
        return [lowered[c] for c in close]

    def document(self, path: str):
        resolved = self.resolve(path)
        if resolved is None:
            return None
        return self.service.document(resolved)

    def source_status(self) -> dict:
        source = self.scope.site.source
        last = getattr(source, "last_sync_at", None)
        return {
            "sync_status": source.last_sync_status,
            "sync_error": source.last_sync_error or "",
            "last_sync_at": last.isoformat() if last else None,
        }

    def availability_error(self) -> str:
        """Why no documents can be served (expired credentials, ...), or ``""``."""
        if self.paths():
            return ""
        error = self.service.provider_error
        if not error:
            source = self.scope.site.source
            if source.last_sync_status == "error":
                error = source.last_sync_error or ""
        return error

    def get_scope_dict(self) -> dict:
        return {
            "server": {
                "id": self.scope.server.pk,
                "name": self.scope.server.name,
                "slug": self.scope.server.slug,
            },
            "site": {
                "id": self.scope.site.pk,
                "name": self.scope.site.name,
                "slug": self.scope.site.slug,
            },
            "section": _node_summary(self.scope.section),
            "group": _node_summary(self.scope.group),
            "allow_private": self.scope.allow_private,
            "prefix": self.scope.prefix,
            "source": self.source_status(),
            "document_count": len(self.paths()),
        }
