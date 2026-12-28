import uuid
from unittest.mock import patch

from problems.models import PullRequest, TicketFile
from users.models import Submission

from .base import TicketsTestCase


class CodeReviewTestCase(TicketsTestCase):
    def make_code_review_ticket(self):
        return self.make_ticket(is_code_review=True)

    def make_pull_request(self, ticket, title='Fix cache', is_mergeable=True):
        return PullRequest.objects.create(
            ticket=ticket, title=title, description='', is_mergeable=is_mergeable
        )


class CodeReviewTicketDetailTests(CodeReviewTestCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.make_code_review_ticket()
        self.pull_request_one = self.make_pull_request(self.ticket, title='First', is_mergeable=True)
        self.pull_request_two = self.make_pull_request(self.ticket, title='Second', is_mergeable=False)
        self.file_one = TicketFile.objects.create(
            ticket=self.ticket,
            pull_request=self.pull_request_one,
            directory='app/cache.py',
            content='x = 1',
            is_new=True,
            is_modified=False,
        )
        self.file_two = TicketFile.objects.create(
            ticket=self.ticket,
            pull_request=self.pull_request_two,
            directory='app/views.py',
            content='y = 2',
            is_new=False,
            is_modified=True,
        )
        self.unlinked_file = TicketFile.objects.create(
            ticket=self.ticket, directory='README.md', content='# docs'
        )
        self.hidden_file = TicketFile.objects.create(
            ticket=self.ticket,
            pull_request=self.pull_request_one,
            directory='tests/test_hidden.py',
            content='secret',
            is_hidden=True,
        )

    def get_detail(self):
        response = self.client.get(f'/api/tickets/{self.ticket.id}/')
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_detail_exposes_code_review_flag_and_pull_requests(self):
        data = self.get_detail()

        self.assertTrue(data['is_code_review'])
        pull_requests = {row['id']: row for row in data['pull_requests']}
        self.assertEqual(set(pull_requests), {str(self.pull_request_one.id), str(self.pull_request_two.id)})
        for row in pull_requests.values():
            self.assertEqual(set(row), {'id', 'title', 'description', 'pr_files'})
            self.assertNotIn('is_mergeable', row)
        self.assertEqual(pull_requests[str(self.pull_request_one.id)]['title'], 'First')
        self.assertEqual(pull_requests[str(self.pull_request_one.id)]['description'], '')
        self.assertEqual(pull_requests[str(self.pull_request_two.id)]['title'], 'Second')

    def test_detail_files_report_pull_request_and_change_flags(self):
        files = {row['directory']: row for row in self.get_detail()['files']}

        self.assertEqual(files['app/cache.py']['pull_request_id'], str(self.pull_request_one.id))
        self.assertTrue(files['app/cache.py']['is_new'])
        self.assertFalse(files['app/cache.py']['is_modified'])
        self.assertEqual(files['app/views.py']['pull_request_id'], str(self.pull_request_two.id))
        self.assertFalse(files['app/views.py']['is_new'])
        self.assertTrue(files['app/views.py']['is_modified'])
        self.assertIsNone(files['README.md']['pull_request_id'])
        self.assertNotIn('tests/test_hidden.py', files)

    def test_pull_request_files_hide_hidden_test_files(self):
        pull_requests = {row['id']: row for row in self.get_detail()['pull_requests']}

        self.assertEqual(
            [row['directory'] for row in pull_requests[str(self.pull_request_one.id)]['pr_files']],
            ['app/cache.py'],
        )
        self.assertEqual(
            [row['directory'] for row in pull_requests[str(self.pull_request_two.id)]['pr_files']],
            ['app/views.py'],
        )

    def test_detail_does_not_leak_hidden_files(self):
        self.assertNotIn('secret', str(self.get_detail()))

    def test_query_count_does_not_grow_with_pull_requests_and_files(self):
        with self.assertNumQueries(4):
            self.get_detail()


class CodeReviewSubmitTests(CodeReviewTestCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.make_code_review_ticket()
        self.pull_request_one = self.make_pull_request(self.ticket, title='First', is_mergeable=True)
        self.pull_request_two = self.make_pull_request(self.ticket, title='Second', is_mergeable=False)
        self.url = f'/api/tickets/{self.ticket.id}/submit/'

    def submit(self, payload):
        with patch('problems.views.evaluate_tasks.apply_async') as delay:
            response = self.client.post(self.url, payload, format='json')
        return response, delay

    def answers(self, *items):
        return {
            'code_review': [
                {'id': str(pull_request.id), 'is_mergeable': is_mergeable}
                for pull_request, is_mergeable in items
            ]
        }

    def assert_rejected(self, payload):
        response, delay = self.submit(payload)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Submission.objects.count(), 0)
        delay.assert_not_called()
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.submission_count, 0)
        return response

    def test_requires_authentication(self):
        self.client.force_authenticate(None)

        response, delay = self.submit(self.answers((self.pull_request_one, True), (self.pull_request_two, False)))

        self.assertEqual(response.status_code, 401)
        self.assertEqual(Submission.objects.count(), 0)
        delay.assert_not_called()

    def test_valid_answers_complete_the_submission_without_queueing(self):
        self.ticket.version = 3
        self.ticket.save(update_fields=['version'])

        response, delay = self.submit(
            self.answers((self.pull_request_two, False), (self.pull_request_one, True))
        )

        self.assertEqual(response.status_code, 201)
        delay.assert_not_called()
        submission = Submission.objects.get()
        self.assertEqual(submission.user, self.user)
        self.assertEqual(submission.ticket, self.ticket)
        self.assertEqual(submission.status, 'done')
        self.assertIsNone(submission.ticket_score)
        self.assertEqual(submission.code_review_score, 2)
        self.assertEqual(submission.ticket_version, 3)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.submission_count, 1)
        self.assertEqual(response.data['id'], str(submission.id))
        self.assertEqual(response.data['status'], 'done')
        self.assertIsNone(response.data['ticket_score'])
        self.assertEqual(response.data['code_review_score'], 2)
        self.assertEqual(response.data['ticket_version'], 3)
        self.assertEqual(response.data['ticket']['id'], str(self.ticket.id))

    def test_score_counts_only_matching_mergeability_answers(self):
        response, delay = self.submit(
            self.answers((self.pull_request_one, True), (self.pull_request_two, True))
        )

        self.assertEqual(response.status_code, 201)
        delay.assert_not_called()
        self.assertEqual(Submission.objects.get().code_review_score, 1)

    def test_answers_must_include_every_pull_request(self):
        self.assert_rejected(self.answers((self.pull_request_one, True)))

    def test_duplicate_pull_request_answers_are_rejected(self):
        self.assert_rejected(self.answers((self.pull_request_one, True), (self.pull_request_one, False)))

    def test_unknown_pull_request_answer_is_rejected(self):
        payload = self.answers((self.pull_request_one, True))
        payload['code_review'].append({'id': str(uuid.uuid4()), 'is_mergeable': False})

        self.assert_rejected(payload)

    def test_missing_code_review_key_is_rejected(self):
        self.assert_rejected({})

    def test_files_payload_does_not_skip_code_review_validation(self):
        self.assert_rejected({'files': {'main.py': 'print(1)'}})

    def test_non_list_code_review_is_rejected(self):
        self.assert_rejected({'code_review': 'not-a-list'})

    def test_non_object_body_is_rejected(self):
        self.assert_rejected([{'id': str(self.pull_request_one.id), 'is_mergeable': True}])

    def test_invalid_pull_request_id_is_rejected(self):
        self.assert_rejected({'code_review': [{'id': 'not-a-uuid', 'is_mergeable': True}]})

    def test_missing_is_mergeable_is_rejected(self):
        self.assert_rejected({'code_review': [{'id': str(self.pull_request_one.id)}]})

    def test_invalid_is_mergeable_is_rejected(self):
        self.assert_rejected(
            {'code_review': [{'id': str(self.pull_request_one.id), 'is_mergeable': 'maybe'}]}
        )

    def test_pending_or_rejected_ticket_is_rejected(self):
        for status in ('pending', 'rejected'):
            with self.subTest(status=status):
                self.ticket.status = status
                self.ticket.save(update_fields=['status'])
                self.assert_rejected(self.answers((self.pull_request_one, True), (self.pull_request_two, False)))

    def test_unknown_ticket_is_404(self):
        response = self.client.post(f'/api/tickets/{uuid.uuid4()}/submit/', {}, format='json')

        self.assertEqual(response.status_code, 404)


class CodeReviewSubmissionReadTests(CodeReviewTestCase):
    def setUp(self):
        super().setUp()
        self.ticket = self.make_code_review_ticket()
        self.submission = Submission.objects.create(
            user=self.user,
            ticket=self.ticket,
            status='done',
            ticket_score=None,
            code_review_score=1,
            ticket_version=self.ticket.version,
        )

    def test_score_endpoint_returns_code_review_score(self):
        response = self.client.get(f'/api/tickets/{self.submission.id}/score/')

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['ticket_score'])
        self.assertEqual(response.data['code_review_score'], 1)
        self.assertEqual(response.data['ticket']['is_code_review'], True)

    def test_history_endpoint_returns_code_review_score(self):
        response = self.client.get('/api/tickets/history/')

        self.assertEqual(response.status_code, 200)
        row = response.data['results'][0]
        self.assertIsNone(row['ticket_score'])
        self.assertEqual(row['code_review_score'], 1)
