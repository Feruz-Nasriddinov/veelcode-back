from django.core.exceptions import ValidationError
from django.test import override_settings

from problems.models import Problem, ProblemFile, UpdateProblem
from uploader.services import accept_update, reject_update

from .base import UploaderTestCase


class ApplyUpdateTests(UploaderTestCase):
    def setUp(self):
        super().setUp()
        self.problem = Problem.objects.create(
            title='Fix the cache', description='A broken cache layer',
            difficulty='medium', status='accepted', created_by=self.user,
            field='backend', language='python', framework='django',
        )
        self.problem_file = ProblemFile.objects.create(
            problem=self.problem, directory='tests/test_cache.py', content='x = 1', is_hidden=True
        )
        self.update = UpdateProblem.objects.create(
            title='Bump x', problem=self.problem, problem_file=self.problem_file, new_content='x = 2'
        )

    def test_accept_replaces_file_content(self):
        accept_update(self.update.id)

        self.problem_file.refresh_from_db()
        self.update.refresh_from_db()
        self.problem.refresh_from_db()
        self.assertEqual(self.problem_file.content, 'x = 2')
        self.assertEqual(self.update.status, 'accepted')
        self.assertEqual(self.problem.version, 2)

    def test_accept_rejects_other_pending_updates_to_the_same_file(self):
        other_file = ProblemFile.objects.create(problem=self.problem, directory='app/views.py', content='y = 1')
        competing = UpdateProblem.objects.create(
            title='Bump x again', problem=self.problem, problem_file=self.problem_file, new_content='x = 3'
        )
        unrelated = UpdateProblem.objects.create(
            title='Bump y', problem=self.problem, problem_file=other_file, new_content='y = 2'
        )

        accept_update(self.update.id)

        competing.refresh_from_db()
        unrelated.refresh_from_db()
        self.assertEqual(competing.status, 'rejected')
        self.assertEqual(unrelated.status, 'pending')

    def test_accepting_twice_applies_once(self):
        accept_update(self.update.id)
        self.problem_file.content = 'changed later'
        self.problem_file.save()

        accept_update(self.update.id)

        self.problem_file.refresh_from_db()
        self.problem.refresh_from_db()
        self.assertEqual(self.problem_file.content, 'changed later')
        self.assertEqual(self.problem.version, 2)

    def test_rejected_update_cannot_be_accepted(self):
        reject_update(self.update.id)

        accept_update(self.update.id)

        self.problem_file.refresh_from_db()
        self.update.refresh_from_db()
        self.assertEqual(self.problem_file.content, 'x = 1')
        self.assertEqual(self.update.status, 'rejected')

    @override_settings(PROBLEM_MAX_TOTAL_CHARS=10)
    def test_accept_refuses_update_over_total_size_limit(self):
        ProblemFile.objects.create(problem=self.problem, directory='app/views.py', content='y = 2')
        self.update.new_content = 'x = 123456'
        self.update.save()

        with self.assertRaises(ValidationError):
            accept_update(self.update.id)

        self.problem_file.refresh_from_db()
        self.update.refresh_from_db()
        self.assertEqual(self.problem_file.content, 'x = 1')
        self.assertEqual(self.update.status, 'pending')

    def test_reject_leaves_file_unchanged(self):
        reject_update(self.update.id)

        self.problem_file.refresh_from_db()
        self.update.refresh_from_db()
        self.assertEqual(self.problem_file.content, 'x = 1')
        self.assertEqual(self.update.status, 'rejected')
