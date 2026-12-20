import os
from io import StringIO
from pathlib import PurePosixPath
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from core.constants import TEST_PASSWORD
from daily_tasks.models import Choice, Question
from problems.models import Comment, Problem, ProblemFile
from problems.serializers import validate_submission_path
from problems.services.evaluators import get_evaluator
from users.models import Submission, User


@override_settings(DEBUG=True)
@patch.dict(os.environ, {'SEED_PASSWORD': TEST_PASSWORD})
class SeedCommandTests(TestCase):
    def seed(self):
        call_command('seed', stdout=StringIO())

    def counts(self):
        return [model.objects.count() for model in (User, Problem, ProblemFile, Comment, Submission, Question, Choice)]

    def test_every_seeded_problem_can_be_graded(self):
        self.seed()

        self.assertTrue(Problem.objects.exists())
        for problem in Problem.objects.prefetch_related('files'):
            with self.subTest(problem=problem.title):
                self.assertIsNotNone(get_evaluator(problem))
                hidden_tests = [
                    f.directory for f in problem.files.all()
                    if f.is_hidden and f.directory.endswith('.py') and PurePosixPath(f.directory).name != 'conftest.py'
                ]
                self.assertTrue(hidden_tests)
                for file in problem.files.all():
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

    @override_settings(DEBUG=False)
    def test_refuses_to_run_without_debug(self):
        with self.assertRaises(CommandError):
            self.seed()

        self.assertFalse(Problem.objects.exists())
