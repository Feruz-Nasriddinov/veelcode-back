import os
from datetime import timedelta
from io import StringIO
from pathlib import PurePosixPath
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from core.constants import TEST_PASSWORD
from daily_tasks.models import Choice, Question
from problems.models import Comment, PullRequest, Ticket, TicketFile
from problems.serializers import validate_submission_path
from problems.services.evaluators import get_evaluator
from users.models import Submission, User


@override_settings(DEBUG=True)
@patch.dict(os.environ, {'SEED_PASSWORD': TEST_PASSWORD})
class SeedCommandTests(TestCase):
    def seed(self):
        call_command('seed', stdout=StringIO())

    def counts(self):
        return [
            model.objects.count()
            for model in (User, Ticket, TicketFile, PullRequest, Comment, Submission, Question, Choice)
        ]

    def test_every_seeded_ticket_can_be_graded(self):
        self.seed()

        self.assertTrue(Ticket.objects.exists())
        for ticket in Ticket.objects.prefetch_related('files', 'pull_requests'):
            if ticket.is_code_review:
                self.assertTrue(ticket.pull_requests.exists())
                continue
            with self.subTest(ticket=ticket.title):
                self.assertIsNotNone(get_evaluator(ticket))
                hidden_tests = [
                    f.directory for f in ticket.files.all()
                    if f.is_hidden and f.directory.endswith('.py') and PurePosixPath(f.directory).name != 'conftest.py'
                ]
                self.assertTrue(hidden_tests)
                for file in ticket.files.all():
                    self.assertIsNone(validate_submission_path(file.directory), file.directory)

    def test_seeded_code_review_tickets_have_pull_requests_and_files(self):
        self.seed()

        tickets = list(Ticket.objects.filter(is_code_review=True).prefetch_related('files', 'pull_requests'))
        self.assertGreaterEqual(len(tickets), 8)
        for ticket in tickets:
            with self.subTest(ticket=ticket.title):
                self.assertEqual(ticket.status, 'accepted')
                pull_requests = list(ticket.pull_requests.all())
                self.assertGreaterEqual(len(pull_requests), 2)
                self.assertTrue(any(pr.is_mergeable for pr in pull_requests))
                self.assertTrue(any(not pr.is_mergeable for pr in pull_requests))
                for pull_request in pull_requests:
                    self.assertTrue(
                        pull_request.pr_files.filter(is_modified=True).exists()
                        or pull_request.pr_files.filter(is_new=True).exists()
                    )
                files = list(ticket.files.all())
                self.assertTrue(
                    any(f.directory == 'README.md' and f.pull_request_id is None for f in files)
                )
                for file in files:
                    self.assertIsNone(validate_submission_path(file.directory), file.directory)

    def test_today_has_one_question_per_domain_with_one_correct_choice(self):
        self.seed()

        today = Question.objects.filter(date=timezone.localdate())
        self.assertEqual(sorted(today.values_list('domain', flat=True)), ['backend', 'devops', 'frontend'])
        for question in today:
            with self.subTest(domain=question.domain):
                self.assertEqual(question.choices.filter(is_correct=True).count(), 1)
                self.assertGreater(question.choices.count(), 1)

    def test_running_twice_does_not_duplicate_data(self):
        self.seed()
        first = self.counts()

        self.seed()

        self.assertEqual(self.counts(), first)

    def test_seeded_submissions_keep_randomized_dates(self):
        before = timezone.now()
        self.seed()

        submissions = list(Submission.objects.all())
        self.assertTrue(submissions)
        self.assertTrue(any(s.created_at < before - timedelta(days=30) for s in submissions))
        self.assertTrue(all(s.created_at <= timezone.now() for s in submissions))

    @override_settings(DEBUG=False)
    def test_refuses_to_run_without_debug(self):
        with self.assertRaises(CommandError):
            self.seed()

        self.assertFalse(Ticket.objects.exists())
