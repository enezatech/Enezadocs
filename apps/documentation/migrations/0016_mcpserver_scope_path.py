from django.db import migrations, models


def backfill_scope_path(apps, schema_editor):
    MCPServer = apps.get_model("documentation", "MCPServer")
    for server in MCPServer.objects.select_related("section", "group"):
        node = server.group or server.section
        if node is not None:
            server.scope_path = (node.path or "").strip("/")
            server.save(update_fields=["scope_path"])


class Migration(migrations.Migration):

    dependencies = [
        ("documentation", "0015_homepage_allow_registration"),
    ]

    operations = [
        migrations.AddField(
            model_name="mcpserver",
            name="scope_path",
            field=models.CharField(
                blank=True,
                default="",
                editable=False,
                help_text="Folder prefix snapshot. Keeps the scope fixed if the section/group node is deleted.",
                max_length=500,
                verbose_name="scope path",
            ),
        ),
        migrations.RunPython(backfill_scope_path, migrations.RunPython.noop),
    ]
