import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0006_remove_submission_score_submission_code_review_score_and_more'),
        ('problems', '0014_rename_problem_to_ticket'),
    ]

    operations = [
        migrations.RenameField(
            model_name='submission',
            old_name='problem',
            new_name='ticket',
        ),
        migrations.RenameField(
            model_name='submission',
            old_name='problem_score',
            new_name='ticket_score',
        ),
        migrations.RenameField(
            model_name='submission',
            old_name='problem_version',
            new_name='ticket_version',
        ),
        migrations.AlterField(
            model_name='submission',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
    ]
