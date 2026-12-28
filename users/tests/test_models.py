from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.constants import TEST_PASSWORD
from users.models import SocialAccount, Submission, User, UserLocation

from .base import UsersTestCase


class UserModelTests(TestCase):
    def test_create_user_hashes_the_password(self):
        user = User.objects.create_user(username='ryota', email='ryota@example.com', password=TEST_PASSWORD)

        self.assertNotEqual(user.password, TEST_PASSWORD)
        self.assertTrue(user.check_password(TEST_PASSWORD))

    def test_create_superuser(self):
        user = User.objects.create_superuser(username='root', email='root@example.com', password=TEST_PASSWORD)

        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_username_with_at_sign_is_invalid(self):
        user = User(username='ryota@home', email='ryota@example.com')

        with self.assertRaises(ValidationError) as ctx:
            user.full_clean()

        self.assertIn('username', ctx.exception.error_dict)

    def test_username_allows_dot_dash_underscore_plus(self):
        user = User(username='ry.ota_1-x+y', email='ryota@example.com')
        user.set_password(TEST_PASSWORD)

        user.full_clean()

    def test_blank_email_is_invalid(self):
        user = User(username='ryota', email='')

        with self.assertRaises(ValidationError) as ctx:
            user.full_clean()

        self.assertIn('email', ctx.exception.error_dict)

    def test_malformed_email_is_invalid(self):
        user = User(username='ryota', email='not-an-email')

        with self.assertRaises(ValidationError) as ctx:
            user.full_clean()

        self.assertIn('email', ctx.exception.error_dict)


class UserUniquenessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='ryota', email='ryota@example.com', password=TEST_PASSWORD
        )

    def test_exact_duplicate_username_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username='ryota', email='other@example.com', password=TEST_PASSWORD)

    def test_case_insensitive_duplicate_username_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username='RyOtA', email='other@example.com', password=TEST_PASSWORD)

    def test_exact_duplicate_email_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username='other', email='ryota@example.com', password=TEST_PASSWORD)

    def test_case_insensitive_duplicate_email_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(username='other', email='RYOTA@EXAMPLE.COM', password=TEST_PASSWORD)

    def test_lookup_is_case_insensitive_both_ways(self):
        self.assertEqual(User.objects.get(username__iexact='RYOTA'), self.user)
        self.assertEqual(User.objects.get(email__iexact='Ryota@Example.com'), self.user)


class SubmissionModelTests(UsersTestCase):
    def test_defaults(self):
        submission = Submission.objects.create(user=self.user, ticket=self.ticket)

        self.assertEqual(submission.ticket_score, 0)
        self.assertEqual(submission.code_review_score, 0)
        self.assertEqual(submission.status, 'pending')
        self.assertIsNone(submission.error_message)

    def test_code_review_submission_can_have_no_ticket_score(self):
        submission = Submission.objects.create(
            user=self.user, ticket=self.ticket, status='done', ticket_score=None, code_review_score=2
        )

        submission.refresh_from_db()
        self.assertIsNone(submission.ticket_score)
        self.assertEqual(submission.code_review_score, 2)

    def test_str(self):
        submission = self.make_submission(ticket_score=80)

        self.assertEqual(str(submission), 'ryota-80')

    def test_related_names(self):
        submission = self.make_submission()

        self.assertIn(submission, self.user.submissions.all())
        self.assertIn(submission, self.ticket.submissions.all())

    def test_deleting_the_user_deletes_their_submissions(self):
        self.make_submission(user=self.other)

        self.other.delete()

        self.assertEqual(Submission.objects.count(), 0)

    def test_deleting_the_ticket_cascades_to_submissions(self):
        self.make_submission()

        self.ticket.delete()

        self.assertEqual(Submission.objects.count(), 0)


class UserLocationModelTests(UsersTestCase):
    def test_timezone_defaults_to_utc(self):
        location = UserLocation.objects.create(user=self.user)

        self.assertEqual(location.timezone, 'UTC')

    def test_str(self):
        location = UserLocation.objects.create(user=self.user, timezone='Asia/Tokyo')

        self.assertEqual(str(location), 'ryota - Asia/Tokyo')

    def test_related_name(self):
        location = UserLocation.objects.create(user=self.user)

        self.assertEqual(self.user.location, location)


class SocialAccountModelTests(UsersTestCase):
    def make_account(self, user=None, provider=SocialAccount.GOOGLE, provider_user_id='1234567890'):
        return SocialAccount.objects.create(
            user=user or self.user, provider=provider, provider_user_id=provider_user_id
        )

    def test_str(self):
        self.assertEqual(str(self.make_account()), 'ryota - google')

    def test_related_name(self):
        account = self.make_account()

        self.assertEqual(list(self.user.social_accounts.all()), [account])

    def test_one_user_can_link_both_providers(self):
        self.make_account(provider=SocialAccount.GOOGLE)
        self.make_account(provider=SocialAccount.GITHUB, provider_user_id='42')

        self.assertEqual(self.user.social_accounts.count(), 2)

    def test_the_same_id_on_a_different_provider_is_allowed(self):
        self.make_account(provider=SocialAccount.GOOGLE, provider_user_id='42')
        self.make_account(provider=SocialAccount.GITHUB, provider_user_id='42')

        self.assertEqual(SocialAccount.objects.filter(provider_user_id='42').count(), 2)

    def test_one_provider_account_cannot_be_linked_to_two_users(self):
        self.make_account()

        with transaction.atomic(), self.assertRaises(IntegrityError):
            self.make_account(user=self.other)

    def test_deleting_the_user_deletes_their_links(self):
        # self.other rather than self.user: Ticket.created_by is PROTECT, and
        # the fixture's ticket belongs to self.user.
        self.make_account(user=self.other)

        self.other.delete()

        self.assertEqual(SocialAccount.objects.count(), 0)
