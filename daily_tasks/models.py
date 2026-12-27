from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Question(models.Model):
    #the questions should mostly be domain specific not language or framework related!!!
    DOMAIN_CHOICES = [
        ('backend', 'backend'),
        ('frontend', 'frontend'),
        ('devops', 'devops'),
    ]
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    domain = models.CharField(choices=DOMAIN_CHOICES, max_length=8)
    text = models.CharField(max_length=255)
    date = models.DateField(default=timezone.localdate)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['date', 'domain'], name='daily_question_date_domain_unique'),
        ]

    def __str__(self):
        return f'{self.domain}-{self.text}'

class Choice(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='choices')
    text = models.CharField(max_length=255)
    is_correct = models.BooleanField(default=False)
    description = models.CharField(max_length=255)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['question'],
                condition=Q(is_correct=True),
                name='daily_choice_one_correct_per_question',
            ),
        ]

    def __str__(self):
        return f'{self.question.text}-{self.text}'

class DailyTaskAnswer(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid4,
        editable=False
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='daily_task_answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    choice = models.ForeignKey(Choice, on_delete=models.CASCADE, related_name='answers')
    is_correct = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'question'], name='daily_answer_user_question_unique'),
        ]

    def __str__(self):
        return f'{self.user.username}-{self.question.text}'
