from unittest import mock

from django.test import TestCase

from documentation.models import (
    DocumentationSite,
    DocumentationSource,
    GitHubDocumentationSource,
)
from documentation.services.base import ProviderAuthError
from documentation.services.github import GitHubClient
from documentation.services.structure import rebuild_from_provider_tree
from documentation.services.base import NavigationNode


def _resp(status, body=None, headers=None):
    r = mock.Mock()
    r.status_code = status
    r.headers = headers or {}
    r.json.return_value = body or {}
    return r


class GitHubTests(TestCase):
    def setUp(self):
        self.source = DocumentationSource.objects.create(
            name="g", source_type=DocumentationSource.SourceType.GITHUB,
        )
        self.github = GitHubDocumentationSource.objects.create(
            source=self.source, owner="o", repository="r",
        )
        self.site = DocumentationSite.objects.create(name="S", slug="s", source=self.source)

    def test_expired_token_message(self):
        with mock.patch("requests.get", return_value=_resp(401)):
            with self.assertRaises(ProviderAuthError) as ctx:
                GitHubClient(self.github).get_tree()
        self.assertIn("expired", str(ctx.exception))
        self.assertIn("Sync", str(ctx.exception))

    def test_private_repo_nodes_private(self):
        tree = [NavigationNode(title="Dev", path="Dev", type="folder")]
        with mock.patch("requests.get", return_value=_resp(200, {"private": True})):
            rebuild_from_provider_tree(self.site, tree)
        self.assertEqual(self.site.nodes.get().access, "private")
        self.github.refresh_from_db()
        self.assertTrue(self.github.repo_private)

    def test_public_repo_nodes_public(self):
        tree = [NavigationNode(title="Dev", path="Dev", type="folder")]
        with mock.patch("requests.get", return_value=_resp(200, {"private": False})):
            rebuild_from_provider_tree(self.site, tree)
        self.assertEqual(self.site.nodes.get().access, "public")

    def test_unknown_visibility_fails_closed(self):
        tree = [NavigationNode(title="Dev", path="Dev", type="folder")]
        with mock.patch("requests.get", return_value=_resp(401)):
            rebuild_from_provider_tree(self.site, tree)
        self.assertEqual(self.site.nodes.get().access, "private")


class BuildIndexCommandTests(TestCase):
    def test_if_missing_skips_indexed(self):
        from io import StringIO

        from django.core.management import call_command

        from documentation.models import DocumentationSearchDocument

        source = DocumentationSource.objects.create(
            name="l", source_type=DocumentationSource.SourceType.LOCAL,
        )
        DocumentationSite.objects.create(name="S", slug="s", source=source)
        DocumentationSearchDocument.objects.create(source=source, path="a", title="a")
        out = StringIO()
        call_command("build_docs_index", "--if-missing", stdout=out)
        self.assertIn("Skipped s", out.getvalue())
