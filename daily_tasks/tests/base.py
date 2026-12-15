from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from config.testing import SecureAPIClient
from core.constants import TEST_PASSWORD
from daily_tasks.models import Choice, Question
from users.models import User


class DailyTasksTestCase(TestCase):
    client_class = SecureAPIClient

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(
            username='player', email='player@example.com', password=TEST_PASSWORD
        )
        self.today = timezone.localdate()
        self.question = self.make_question(self.today)
        self.correct = self.question.choices.get(is_correct=True)
        self.wrong = self.question.choices.get(is_correct=False)
        self.client.force_authenticate(self.user)

    def make_question(self, day, domain='backend'):
        question = Question.objects.create(domain=domain, text=f'{domain} question', date=day)
        Choice.objects.create(question=question, text='Right', is_correct=True, description='Why right')
        Choice.objects.create(question=question, text='Wrong', description='Why wrong')
        return question
