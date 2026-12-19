import tempfile
from pathlib import Path

from django.core.cache import cache
from django.test import TestCase, override_settings

from documentation.mcp_server.scoping import ScopedDocumentation, scope_for
from documentation.models import (
    DocumentationNode,
    DocumentationSite,
    DocumentationSource,
    LocalDocumentationSource,
    MCPServer,
    MCPToken,
)


@override_settings(DEBUG=True)
class ScopedDocumentationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        for rel, body in {
            "Dev/guide.md": "# Guide\n\nHello install world",
            "Other/secret.md": "# Secret\n\nnot for you",
        }.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(body, encoding="utf-8")
        source = DocumentationSource.objects.create(
            name="t", source_type=DocumentationSource.SourceType.LOCAL,
        )
        LocalDocumentationSource.objects.create(source=source, root_path=str(root))
        self.site = DocumentationSite.objects.create(name="S", slug="s", source=source)
        self.dev = DocumentationNode.objects.create(
            site=self.site, type="section", title="Dev", path="Dev",
        )
        DocumentationNode.objects.create(
            site=self.site, type="section", title="Other", path="Other",
        )
        self.server = MCPServer.objects.create(
            name="d", slug="d", site=self.site, section=self.dev,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _scoped(self):
        token = MCPToken(server=MCPServer.objects.get(pk=self.server.pk))
        return ScopedDocumentation(scope_for(token))

    def test_out_of_scope_hidden(self):
        scoped = self._scoped()
        self.assertEqual(scoped.paths(), ["Dev/guide"])
        self.assertIsNone(scoped.document("Other/secret"))

    def test_path_variants(self):
        scoped = self._scoped()
        for variant in ("Dev/guide", "/Dev/guide/", "Dev/guide.md", "docs://Dev/guide", "dev/GUIDE"):
            self.assertEqual(scoped.resolve(variant), "Dev/guide", variant)
        self.assertIsNone(scoped.resolve("Other/secret.md"))
        self.assertIn("Dev/guide", scoped.suggest("Dev/guid"))

    def test_scope_survives_node_deletion(self):
        self.dev.delete()
        scoped = self._scoped()
        self.assertEqual(scoped.scope.prefix, "Dev")
        self.assertIsNone(scoped.resolve("Other/secret"))

    def test_search_limit_clamped(self):
        self.assertEqual(self._scoped().search("install", limit=-5) , self._scoped().search("install", limit=1))

    def test_search_falls_back_without_index(self):
        results = self._scoped().search("install")
        self.assertEqual([r["path"] for r in results], ["Dev/guide"])


class ClientConfigTests(TestCase):
    def test_force_https(self):
        from documentation.services.mcp_tokens import force_https

        self.assertEqual(force_https("http://docs.example.com"), "https://docs.example.com")
        self.assertEqual(force_https("http://127.0.0.1:8000"), "http://127.0.0.1:8000")
        self.assertEqual(force_https("https://a.b"), "https://a.b")


class AvailabilityTests(ScopedDocumentationTests):
    def test_error_reported_when_source_failed(self):
        source = self.site.source
        source.last_sync_status = "error"
        source.last_sync_error = "GitHub credentials are expired"
        source.save()
        Path(self.tmp.name, "Dev", "guide.md").unlink()
        Path(self.tmp.name, "Other", "secret.md").unlink()
        cache.clear()
        scoped = self._scoped()
        self.assertIn("expired", scoped.availability_error())
