import uuid
from unittest.mock import patch

from rest_framework.throttling import ScopedRateThrottle

from users.views import ProfileView

from .base import UsersTestCase


class ProfileViewTests(UsersTestCase):
    url = '/api/users/profile/'

    def test_requires_authentication(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_returns_own_submissions_with_ticket_info(self):
        self.user.number_of_done_daily_tasks = 5
        self.user.number_of_correct_daily_tasks = 3
        self.user.save()
        submission = self.make_submission(ticket_score=75)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['user'], {
            'id': self.user.id,
            'username': 'ryota',
            'number_of_done_daily_tasks': 5,
            'number_of_correct_daily_tasks': 3,
            'average_score': 75,
        })
        self.assertEqual(response.data['history']['results'], [{
            'id': str(submission.id),
            'language': 'python',
            'framework': 'django',
            'difficulty': 'medium',
            'ticket_score': 75,
            'code_review_score': 0,
            'created_at': submission.created_at.isoformat().replace('+00:00', 'Z'),
        }])

    def test_average_score_counts_only_done_submissions(self):
        for score in (100, 50, 50):
            self.make_submission(ticket_score=score, status='done')
        self.make_submission(ticket_score=0, status='pending')
        self.make_submission(ticket_score=0, status='failed')
        self.make_submission(user=self.other, ticket_score=0, status='done')

        response = self.client.get(self.url)

        self.assertEqual(response.data['user']['average_score'], 66.67)

    def test_average_score_is_null_without_done_submissions(self):
        self.make_submission(ticket_score=0, status='pending')

        response = self.client.get(self.url)

        self.assertIsNone(response.data['user']['average_score'])

    def test_code_review_submissions_show_code_review_score(self):
        submission = self.make_submission(ticket_score=None, code_review_score=2)

        response = self.client.get(self.url)

        self.assertIsNone(response.data['user']['average_score'])
        row = response.data['history']['results'][0]
        self.assertEqual(row['id'], str(submission.id))
        self.assertIsNone(row['ticket_score'])
        self.assertEqual(row['code_review_score'], 2)

    def test_excludes_other_users_submissions(self):
        self.make_submission(user=self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.data['history']['results'], [])

    def test_newest_submission_comes_first(self):
        self.make_submission(ticket_score=10, created_at=self.aware(2026, 1, 1))
        self.make_submission(ticket_score=20, created_at=self.aware(2026, 2, 1))

        response = self.client.get(self.url)

        self.assertEqual([row['ticket_score'] for row in response.data['history']['results']], [20, 10])

    def test_same_timestamp_falls_back_to_id(self):
        first = self.make_submission(id=uuid.UUID(int=2), ticket_score=20)
        self.make_submission(id=uuid.UUID(int=1), ticket_score=10, created_at=first.created_at)

        response = self.client.get(self.url)

        self.assertEqual([row['ticket_score'] for row in response.data['history']['results']], [20, 10])

    def test_query_count_does_not_grow_with_submissions(self):
        for _ in range(5):
            self.make_submission()

        with self.assertNumQueries(3):
            self.client.get(self.url)


class ProfileThrottleTests(UsersTestCase):
    url = '/api/users/profile/'

    def test_is_throttled(self):
        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {ProfileView.throttle_scope: '2/min'}):
            self.client.get(self.url)
            self.client.get(self.url)

            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 429)
