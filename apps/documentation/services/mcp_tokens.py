from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

TOKEN_SCHEME = "mcp_"
TOKEN_PREFIX_LENGTH = 12
LAST_USED_THROTTLE = timedelta(seconds=60)


def generate_token() -> tuple[str, str]:
    """Return a new ``(raw, prefix)`` token pair.

    Only the prefix is safe to display again; the raw value is shown once at
    creation time and is never persisted.
    """
    raw = f"{TOKEN_SCHEME}{secrets.token_urlsafe(32)}"
    return raw, raw[:TOKEN_PREFIX_LENGTH]


def hash_token(raw: str) -> str:
    """Return the SHA-256 hex digest used to store an MCP token."""
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def resolve_token(raw: str):
    """Return the enabled :class:`MCPToken` for ``raw`` or ``None``.

    Tokens attached to disabled sites are rejected. ``last_used_at`` is
    refreshed at most once per minute to avoid a write on every request.
    """
    if not raw or not raw.strip():
        return None

    from documentation.models import MCPToken

    token = (
        MCPToken.objects.select_related(
            "server",
            "server__site",
            "server__section",
            "server__group",
        )
        .filter(
            token_hash=hash_token(raw.strip()),
            enabled=True,
            server__enabled=True,
            server__site__enabled=True,
        )
        .first()
    )
    if token is None:
        return None

    now = timezone.now()
    if token.last_used_at is None or now - token.last_used_at > LAST_USED_THROTTLE:
        token.last_used_at = now
        token.save(update_fields=["last_used_at"])
    return token


def force_https(base_url: str) -> str:
    """Upgrade ``http://`` to ``https://`` unless the host is local.

    Behind a TLS-terminating proxy Django sees plain HTTP, so
    ``build_absolute_uri`` yields ``http://``; bearer tokens must not be
    advertised over cleartext HTTP.
    """
    from urllib.parse import urlsplit

    if not base_url.lower().startswith("http://"):
        return base_url
    host = (urlsplit(base_url).hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1") or host.endswith(".localhost"):
        return base_url
    return "https://" + base_url[len("http://"):]


def build_client_config(token, base_url: str) -> dict:
    """Return the Kilo ``mcp`` client config for ``token``.

    ``base_url`` is the deployment origin without a trailing slash, e.g.
    ``https://docs.example.com``. The endpoint is ``<base>/<MCP_PATH>/<slug>/``
    and the snippet key is ``<site-slug>-<server-slug>``.
    """
    server = token.server
    mcp_path = getattr(settings, "MCP_PATH", "/mcp") or "/mcp"
    url = f"{force_https(base_url).rstrip('/')}/{mcp_path.strip('/')}/{server.slug}/"
    key = f"{server.site.slug}-{server.slug}"
    return {
        "mcp": {
            key: {
                "type": "remote",
                "url": url,
                "headers": {"Authorization": f"Bearer {token.token}"},
                "enabled": True,
            }
        }
    }
