from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('problems', '0014_rename_problem_to_ticket'),
    ]

    operations = [
        migrations.RenameField(
            model_name='pullrequest',
            old_name='pr_set',
            new_name='ticket',
        ),
    ]
