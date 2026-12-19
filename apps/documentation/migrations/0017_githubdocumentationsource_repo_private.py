from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("documentation", "0016_mcpserver_scope_path"),
    ]

    operations = [
        migrations.AddField(
            model_name="githubdocumentationsource",
            name="repo_private",
            field=models.BooleanField(
                blank=True,
                editable=False,
                help_text="Detected from GitHub on sync. Private repositories import their nodes as private.",
                null=True,
                verbose_name="repository is private",
            ),
        ),
    ]
