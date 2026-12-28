import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('problems', '0013_problem_is_code_review_problemfile_is_modified_and_more'),
        ('users', '0006_remove_submission_score_submission_code_review_score_and_more'),
    ]

    operations = [
        migrations.RenameModel(
            old_name='Problem',
            new_name='Ticket',
        ),
        migrations.RenameModel(
            old_name='ProblemFile',
            new_name='TicketFile',
        ),
        migrations.RenameModel(
            old_name='UpdateProblem',
            new_name='UpdateTicket',
        ),
        migrations.RemoveConstraint(
            model_name='ticketfile',
            name='unique_problem_file_path',
        ),
        migrations.RemoveIndex(
            model_name='comment',
            name='problems_co_problem_9f2ed1_idx',
        ),
        migrations.RenameField(
            model_name='ticketfile',
            old_name='problem',
            new_name='ticket',
        ),
        migrations.RenameField(
            model_name='updateticket',
            old_name='problem',
            new_name='ticket',
        ),
        migrations.RenameField(
            model_name='updateticket',
            old_name='problem_file',
            new_name='ticket_file',
        ),
        migrations.RenameField(
            model_name='comment',
            old_name='problem',
            new_name='ticket',
        ),
        migrations.AddConstraint(
            model_name='ticketfile',
            constraint=models.UniqueConstraint(fields=('ticket', 'directory'), name='unique_ticket_file_path'),
        ),
        migrations.AddIndex(
            model_name='comment',
            index=models.Index(fields=['ticket', '-created_at'], name='problems_co_ticket__c66d69_idx'),
        ),
        migrations.AlterField(
            model_name='comment',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='pullrequest',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='ticket',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='ticketfile',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='updateticket',
            name='id',
            field=models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False),
        ),
    ]
