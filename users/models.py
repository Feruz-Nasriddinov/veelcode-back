import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower

from problems.models import Ticket

username_validator = RegexValidator(
    regex=r'^[A-Za-z0-9_.+-]+\Z',
    message='Username may contain English letters, digits and . + - _ only. "@" is not allowed.',
)

class User(AbstractUser):
    username = models.CharField(
        max_length=150,
        unique=True,
        validators=[username_validator],
        error_messages={'unique': 'A user with that username already exists.'},
    )
    email = models.EmailField(unique=True)
    number_of_done_daily_tasks = models.PositiveIntegerField(default=0)
    number_of_correct_daily_tasks = models.PositiveIntegerField(default=0)
    #TODO -> analysis app should be added and more fields should be introduced in the future

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(Lower('username'), name='user_username_lower_unique'),
            models.UniqueConstraint(Lower('email'), name='user_email_lower_unique'),
        ]

class Submission(models.Model):
    CHOICES = [
        ('pending', 'pending'),
        ('done', 'done'),
        ('failed', 'failed'),
    ]
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='submissions')
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name='submissions')
    ticket_score = models.IntegerField(default=0, null=True, blank=True)
    code_review_score = models.IntegerField(default=0, null=True, blank=True)
    ticket_version = models.PositiveIntegerField(default=1)
    status = models.CharField(choices=CHOICES, max_length=7, default='pending')
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields = ['user', 'created_at'])]

    def __str__(self):
        return f'{self.user.username}-{self.ticket_score}'

class UserLocation(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="location"
    )

    timezone = models.CharField(max_length=50, default='UTC')

    def __str__(self):
        return f'{self.user.username} - {self.timezone}'

class SocialAccount(models.Model):
    GOOGLE = 'google'
    GITHUB = 'github'
    PROVIDERS = [
        (GOOGLE, 'Google'),
        (GITHUB, 'GitHub'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='social_accounts'
    )
    provider = models.CharField(choices=PROVIDERS, max_length=20)
    provider_user_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['provider', 'provider_user_id'],
                name='social_account_provider_user_unique',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.provider}'
