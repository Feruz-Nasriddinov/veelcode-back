from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

from daily_tasks.models import Choice, DailyTaskAnswer, Question
from users.models import UserLocation

from .base import DailyTasksTestCase


class DailyTaskViewTests(DailyTasksTestCase):
    def url(self, day):
        return f'/api/daily-tasks/{day}/'

    def test_requires_authentication(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(self.url(self.today)).status_code, 401)

    def test_returns_todays_question_without_answers(self):
        response = self.client.get(self.url(self.today))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], str(self.question.id))
        self.assertEqual(response.data[0]['domain'], 'backend')
        for choice in response.data[0]['choices']:
            self.assertEqual(set(choice), {'id', 'text'})

    def test_returns_one_question_per_domain(self):
        self.make_question(self.today, domain='frontend')
        self.make_question(self.today, domain='devops')

        response = self.client.get(self.url(self.today))

        self.assertEqual([question['domain'] for question in response.data], ['backend', 'devops', 'frontend'])

    def test_past_date_is_available(self):
        self.make_question(self.today - timedelta(days=3))

        response = self.client.get(self.url(self.today - timedelta(days=3)))

        self.assertEqual(response.status_code, 200)

    def test_future_date_is_hidden(self):
        self.make_question(self.today + timedelta(days=1))

        response = self.client.get(self.url(self.today + timedelta(days=1)))

        self.assertEqual(response.status_code, 404)

    def test_date_without_questions(self):
        response = self.client.get(self.url(self.today - timedelta(days=1)))

        self.assertEqual(response.status_code, 404)

    def test_invalid_date(self):
        for day in ['2026-13-01', '2026-02-30', 'tomorrow']:
            with self.subTest(day=day):
                self.assertEqual(self.client.get(self.url(day)).status_code, 400)

    @patch('django.utils.timezone.now', return_value=datetime(2026, 6, 1, 12, 0, tzinfo=UTC))
    def test_today_follows_user_timezone(self, _now):
        self.make_question(date(2026, 6, 2))

        self.assertEqual(self.client.get(self.url('2026-06-02')).status_code, 404)

        UserLocation.objects.create(user=self.user, timezone='Pacific/Kiritimati')

        self.assertEqual(self.client.get(self.url('2026-06-02')).status_code, 200)


class DailyTaskAnswerViewTests(DailyTasksTestCase):
    def url(self, question_id=None):
        return f'/api/daily-tasks/{question_id or self.question.id}/answer/'

    def answer(self, choice_id, question_id=None):
        return self.client.post(self.url(question_id), {'choice_id': str(choice_id)}, format='json')

    def assert_counters(self, done, correct):
        self.user.refresh_from_db()
        self.assertEqual(self.user.number_of_done_daily_tasks, done)
        self.assertEqual(self.user.number_of_correct_daily_tasks, correct)

    def test_requires_authentication(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.answer(self.correct.id).status_code, 401)

    def test_correct_answer(self):
        response = self.answer(self.correct.id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            'message': 'correct',
            'description': 'Why right',
            'correct_choice_id': self.correct.id,
            'correct_description': 'Why right',
        })
        self.assert_counters(done=1, correct=1)
        self.assertTrue(DailyTaskAnswer.objects.get(user=self.user, question=self.question).is_correct)

    def test_incorrect_answer(self):
        response = self.answer(self.wrong.id)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {
            'message': 'incorrect',
            'description': 'Why wrong',
            'correct_choice_id': self.correct.id,
            'correct_description': 'Why right',
        })
        self.assert_counters(done=1, correct=0)
        self.assertFalse(DailyTaskAnswer.objects.get(user=self.user, question=self.question).is_correct)

    def test_can_answer_only_once(self):
        self.answer(self.wrong.id)

        response = self.answer(self.correct.id)

        self.assertEqual(response.status_code, 409)
        self.assert_counters(done=1, correct=0)
        self.assertEqual(DailyTaskAnswer.objects.count(), 1)

    def test_choice_from_another_question(self):
        other = self.make_question(self.today, domain='devops')

        response = self.answer(other.choices.get(is_correct=True).id)

        self.assertEqual(response.status_code, 400)
        self.assert_counters(done=0, correct=0)

    def test_invalid_payload(self):
        for payload in [{}, {'choice_id': 'not-a-uuid'}, {'choice_id': ''}]:
            with self.subTest(payload=payload):
                response = self.client.post(self.url(), payload, format='json')

                self.assertEqual(response.status_code, 400)
        self.assert_counters(done=0, correct=0)

    def test_unknown_question(self):
        response = self.answer(self.correct.id, question_id='00000000-0000-0000-0000-000000000000')

        self.assertEqual(response.status_code, 404)

    def test_future_question(self):
        future = self.make_question(self.today + timedelta(days=1))

        response = self.answer(future.choices.get(is_correct=True).id, question_id=future.id)

        self.assertEqual(response.status_code, 404)
        self.assert_counters(done=0, correct=0)

    def test_past_question_can_be_answered(self):
        past = self.make_question(self.today - timedelta(days=1))

        response = self.answer(past.choices.get(is_correct=True).id, question_id=past.id)

        self.assertEqual(response.status_code, 200)

    def test_question_without_correct_choice(self):
        question = Question.objects.create(domain='frontend', text='Broken', date=self.today)
        choice = Choice.objects.create(question=question, text='Only', description='None right')

        response = self.answer(choice.id, question_id=question.id)

        self.assertEqual(response.status_code, 404)
        self.assert_counters(done=0, correct=0)
        self.assertFalse(DailyTaskAnswer.objects.exists())
