from unittest.mock import patch

import requests
from django.contrib.auth import get_user_model
from django.test import override_settings

from users.models import SocialAccount, UserLocation

from .base import (
    ACCESS_COOKIE,
    GITHUB_URL,
    GOOGLE_URL,
    LOGOUT_URL,
    ME_URL,
    OAUTH_STATE_URL,
    REFRESH_COOKIE,
    AuthTestCase,
)

User = get_user_model()

GOOGLE_CONNECT_URL = '/api/auth/google/connect/'
GITHUB_CONNECT_URL = '/api/auth/github/connect/'

GOOGLE_TOKEN_URL = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://openidconnect.googleapis.com/v1/userinfo'
GITHUB_TOKEN_URL = 'https://github.com/login/oauth/access_token'
GITHUB_USER_URL = 'https://api.github.com/user'
GITHUB_EMAILS_URL = 'https://api.github.com/user/emails'

OAUTH_SETTINGS = {
    'GOOGLE_OAUTH_CLIENT_ID': 'google-client-id',
    'GOOGLE_OAUTH_CLIENT_SECRET': 'google-client-secret',
    'GOOGLE_OAUTH_REDIRECT_URI': 'http://localhost:3000/auth/google/callback',
    'GITHUB_OAUTH_CLIENT_ID': 'github-client-id',
    'GITHUB_OAUTH_CLIENT_SECRET': 'github-client-secret',
    'GITHUB_OAUTH_REDIRECT_URI': 'http://localhost:3000/auth/github/callback',
}


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        if self.payload is None:
            raise ValueError('not json')
        return self.payload


@override_settings(**OAUTH_SETTINGS)
class SocialLoginTestCase(AuthTestCase):
    def mock_provider(self, routes):
        def fake_request(method, url, **kwargs):
            self.assertIn(url, routes, f'unexpected request to {url}')
            result = routes[url]
            if isinstance(result, Exception):
                raise result
            if isinstance(result, FakeResponse):
                return result
            return FakeResponse(result)

        patcher = patch('authentication.oauth.requests.request', side_effect=fake_request)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def google_routes(self, **overrides):
        routes = {
            GOOGLE_TOKEN_URL: {'access_token': 'google-access-token'},
            GOOGLE_USERINFO_URL: {
                'sub': '1234567890',
                'email': 'ryota@example.com',
                'email_verified': True,
            },
        }
        routes.update(overrides)
        return routes

    def github_routes(self, **overrides):
        routes = {
            GITHUB_TOKEN_URL: {'access_token': 'github-access-token'},
            GITHUB_USER_URL: {'id': 42, 'login': 'ryota'},
            GITHUB_EMAILS_URL: [
                {'email': 'other@example.com', 'primary': False, 'verified': True},
                {'email': 'ryota@example.com', 'primary': True, 'verified': True},
            ],
        }
        routes.update(overrides)
        return routes


class GoogleLoginSuccessTests(SocialLoginTestCase):
    def test_creates_user_and_sets_cookies(self):
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.data.keys()), {'id', 'username', 'email', 'connected_providers'})
        self.assertEqual(response.data['email'], 'ryota@example.com')
        self.assertCookieSet(response, ACCESS_COOKIE)
        self.assertCookieSet(response, REFRESH_COOKIE)

    def test_stores_the_provider_identity(self):
        self.mock_provider(self.google_routes())

        self.social_login(GOOGLE_URL)

        account = SocialAccount.objects.get(provider='google')
        self.assertEqual(account.provider_user_id, '1234567890')
        self.assertEqual(account.user.email, 'ryota@example.com')

    def test_new_user_has_no_usable_password_and_a_location(self):
        self.mock_provider(self.google_routes())

        self.social_login(GOOGLE_URL)

        user = User.objects.get(email='ryota@example.com')
        self.assertFalse(user.has_usable_password())
        self.assertEqual(UserLocation.objects.get(user=user).timezone, 'UTC')

    def test_username_comes_from_the_email_local_part(self):
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.data['username'], 'ryota')

    def test_username_is_deduplicated(self):
        self.create_user(username='ryota', email='taken@example.com')
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.data['username'], 'ryota2')

    def test_second_login_reuses_the_same_user(self):
        self.mock_provider(self.google_routes())

        first = self.social_login(GOOGLE_URL)
        second = self.social_login(GOOGLE_URL)

        self.assertEqual(first.data['id'], second.data['id'])
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 1)

    def test_refuses_to_link_to_an_existing_password_account(self):
        self.create_user(username='ryota', email='ryota@example.com')
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(SocialAccount.objects.count(), 0)
        self.assertIsNone(self.cookie(response, ACCESS_COOKIE))

    def test_links_to_an_existing_social_only_account_with_the_same_email(self):
        self.mock_provider(self.google_routes())
        first = self.social_login(GOOGLE_URL)
        self.mock_provider(self.github_routes(**{GITHUB_EMAILS_URL: [
            {'email': 'ryota@example.com', 'primary': True, 'verified': True},
        ]}))

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.data['id'], first.data['id'])
        self.assertEqual(User.objects.count(), 1)

    def test_no_token_in_response_body(self):
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)
        body = response.content.decode()

        self.assertNotIn('google-access-token', body)
        self.assertNotIn(self.cookie(response, ACCESS_COOKIE).value, body)

    def test_sends_the_expected_token_exchange_and_profile_requests(self):
        request = self.mock_provider(self.google_routes())

        self.social_login(GOOGLE_URL, code='the-code')

        token_call, userinfo_call = request.call_args_list
        self.assertEqual(token_call.args, ('POST', GOOGLE_TOKEN_URL))
        self.assertEqual(token_call.kwargs['data'], {
            'code': 'the-code',
            'client_id': 'google-client-id',
            'client_secret': 'google-client-secret',
            'redirect_uri': 'http://localhost:3000/auth/google/callback',
            'grant_type': 'authorization_code',
        })
        self.assertEqual(userinfo_call.args, ('GET', GOOGLE_USERINFO_URL))
        self.assertEqual(userinfo_call.kwargs['headers'], {'Authorization': 'Bearer google-access-token'})


class GoogleLoginFailureTests(SocialLoginTestCase):
    def assertRejected(self, response):
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(ACCESS_COOKIE, response.cookies)
        self.assertNotIn(REFRESH_COOKIE, response.cookies)
        self.assertFalse(User.objects.exists())

    def test_missing_code(self):
        response = self.client.post(GOOGLE_URL, {}, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('code', response.data)

    def test_invalid_code(self):
        self.mock_provider(
            self.google_routes(**{GOOGLE_TOKEN_URL: {'error': 'invalid_grant'}})
        )

        response = self.social_login(GOOGLE_URL)

        self.assertRejected(response)
        self.assertCookieCleared(response, 'oauth_state')

    def test_missing_account_id(self):
        self.mock_provider(self.google_routes(**{
            GOOGLE_USERINFO_URL: {'email': 'ryota@example.com', 'email_verified': True},
        }))

        response = self.social_login(GOOGLE_URL)

        self.assertRejected(response)
        self.assertEqual(response.data['detail'], 'Google did not return an account id.')

    def test_rejected_token_exchange(self):
        self.mock_provider(
            self.google_routes(**{GOOGLE_TOKEN_URL: FakeResponse({'error': 'bad'}, 401)})
        )

        self.assertRejected(self.social_login(GOOGLE_URL))

    def test_unverified_email(self):
        self.mock_provider(
            self.google_routes(
                **{
                    GOOGLE_USERINFO_URL: {
                        'sub': '1234567890',
                        'email': 'ryota@example.com',
                        'email_verified': False,
                    }
                }
            )
        )

        response = self.social_login(GOOGLE_URL)

        self.assertRejected(response)
        self.assertEqual(
            response.data['detail'], 'Your Google account has no verified email address.'
        )

    def test_provider_unreachable(self):
        self.mock_provider(
            self.google_routes(**{GOOGLE_TOKEN_URL: requests.ConnectionError('boom')})
        )

        self.assertRejected(self.social_login(GOOGLE_URL))

    def test_logs_the_provider_error_without_secrets(self):
        self.mock_provider(self.google_routes(**{GOOGLE_TOKEN_URL: FakeResponse(
            {'error': 'redirect_uri_mismatch', 'error_description': 'Bad Request'}, 400
        )}))

        with self.assertLogs('authentication.oauth', 'WARNING') as logs:
            response = self.social_login(GOOGLE_URL, code='secret-auth-code')

        self.assertRejected(response)
        self.assertEqual(response.data['detail'], 'The identity provider rejected the request.')
        output = '\n'.join(logs.output)
        self.assertIn('redirect_uri_mismatch', output)
        self.assertIn('status=400', output)
        self.assertNotIn('google-client-secret', output)
        self.assertNotIn('secret-auth-code', output)

    def test_unreadable_response(self):
        self.mock_provider(
            self.google_routes(**{GOOGLE_TOKEN_URL: FakeResponse(None)})
        )

        self.assertRejected(self.social_login(GOOGLE_URL))

    @override_settings(GOOGLE_OAUTH_CLIENT_SECRET='')
    def test_provider_not_configured(self):
        self.mock_provider({})

        response = self.social_login(GOOGLE_URL)

        self.assertRejected(response)
        self.assertEqual(response.data['detail'], 'This login provider is not configured.')

    def test_inactive_user_is_rejected(self):
        user = User.objects.create_user(username='ryota', email='ryota@example.com', password=None)
        user.is_active = False
        user.save(update_fields=['is_active'])
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], 'This account is not active.')
        self.assertNotIn(ACCESS_COOKIE, response.cookies)


class GithubLoginTests(SocialLoginTestCase):
    def test_uses_the_primary_verified_email(self):
        self.mock_provider(self.github_routes())

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['email'], 'ryota@example.com')
        self.assertEqual(response.data['username'], 'ryota')
        self.assertCookieSet(response, ACCESS_COOKIE)

    def test_falls_back_to_any_verified_email(self):
        self.mock_provider(
            self.github_routes(
                **{
                    GITHUB_EMAILS_URL: [
                        {'email': 'unverified@example.com', 'primary': True, 'verified': False},
                        {'email': 'backup@example.com', 'primary': False, 'verified': True},
                    ]
                }
            )
        )

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['email'], 'backup@example.com')

    def test_stores_the_provider_identity(self):
        self.mock_provider(self.github_routes())

        self.social_login(GITHUB_URL)

        account = SocialAccount.objects.get(provider='github')
        self.assertEqual(account.provider_user_id, '42')

    def test_google_and_github_accounts_share_one_user(self):
        self.mock_provider(self.github_routes())
        github = self.social_login(GITHUB_URL)

        self.mock_provider(self.google_routes())
        google = self.social_login(GOOGLE_URL)

        self.assertEqual(github.data['id'], google.data['id'])
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 2)

    def test_no_verified_email(self):
        self.mock_provider(
            self.github_routes(
                **{
                    GITHUB_EMAILS_URL: [
                        {'email': 'ryota@example.com', 'primary': True, 'verified': False}
                    ]
                }
            )
        )

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'], 'Your GitHub account has no verified email address.'
        )
        self.assertFalse(User.objects.exists())

    def test_invalid_code(self):
        self.mock_provider(
            self.github_routes(**{GITHUB_TOKEN_URL: {'error': 'bad_verification_code'}})
        )

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'], 'The authorization code is invalid or expired.'
        )
        self.assertFalse(User.objects.exists())

    def test_logs_the_token_exchange_error_without_secrets(self):
        self.mock_provider(self.github_routes(**{GITHUB_TOKEN_URL: {
            'error': 'bad_verification_code',
            'error_description': 'The code passed is incorrect or expired.',
        }}))

        with self.assertLogs('authentication.oauth', 'WARNING') as logs:
            response = self.social_login(GITHUB_URL, code='secret-auth-code')

        self.assertEqual(response.status_code, 400)
        output = '\n'.join(logs.output)
        self.assertIn('bad_verification_code', output)
        self.assertNotIn('github-client-secret', output)
        self.assertNotIn('secret-auth-code', output)

    def test_username_falls_back_when_login_is_missing(self):
        self.mock_provider(self.github_routes(**{GITHUB_USER_URL: {'id': 42}}))

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.data['username'], 'user')

    def test_unsafe_characters_are_stripped_from_the_username(self):
        self.mock_provider(self.github_routes(**{GITHUB_USER_URL: {'id': 42, 'login': 'ry ota!<b>'}}))

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.data['username'], 'ryotab')
        User.objects.get(username='ryotab').full_clean()

    def test_sends_json_accept_header_and_credentials_to_github(self):
        request = self.mock_provider(self.github_routes())

        self.social_login(GITHUB_URL, code='the-code')

        token_call = request.call_args_list[0]
        self.assertEqual(token_call.args, ('POST', GITHUB_TOKEN_URL))
        self.assertEqual(token_call.kwargs['headers'], {'Accept': 'application/json'})
        self.assertEqual(token_call.kwargs['data'], {
            'code': 'the-code',
            'client_id': 'github-client-id',
            'client_secret': 'github-client-secret',
            'redirect_uri': 'http://localhost:3000/auth/github/callback',
        })

    def test_missing_account_id(self):
        self.mock_provider(self.github_routes(**{GITHUB_USER_URL: {'login': 'ryota'}}))

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], 'GitHub did not return an account id.')
        self.assertFalse(User.objects.exists())

    def test_unreadable_email_list(self):
        self.mock_provider(self.github_routes(**{GITHUB_EMAILS_URL: {'message': 'Bad credentials'}}))

        response = self.social_login(GITHUB_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], 'GitHub returned an unreadable email list.')
        self.assertFalse(User.objects.exists())


@override_settings(**OAUTH_SETTINGS)
class OAuthStateTests(SocialLoginTestCase):
    def test_state_endpoint_sets_a_matching_cookie(self):
        response = self.client.get(OAUTH_STATE_URL)

        self.assertEqual(response.status_code, 200)
        morsel = self.assertCookieSet(response, 'oauth_state')
        self.assertEqual(morsel.value, response.data['state'])
        self.assertTrue(morsel['httponly'])

    def test_login_without_a_state_is_rejected(self):
        self.mock_provider(self.google_routes())
        self.client.get(OAUTH_STATE_URL)

        response = self.client.post(GOOGLE_URL, {'code': 'auth-code'}, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_login_with_a_wrong_state_is_rejected(self):
        self.mock_provider(self.google_routes())
        self.client.get(OAUTH_STATE_URL)

        response = self.social_login(GOOGLE_URL, state='attacker-state')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_login_without_the_state_cookie_is_rejected(self):
        self.mock_provider(self.google_routes())
        state = self.client.get(OAUTH_STATE_URL).data['state']
        self.client.cookies.pop('oauth_state')

        response = self.social_login(GOOGLE_URL, state=state)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_the_state_is_single_use(self):
        self.mock_provider(self.google_routes())
        state = self.client.get(OAUTH_STATE_URL).data['state']
        self.client.post(GOOGLE_URL, {'code': 'auth-code', 'state': state}, format='json')

        response = self.client.post(GOOGLE_URL, {'code': 'auth-code', 'state': state}, format='json')

        self.assertEqual(response.status_code, 400)


@override_settings(**OAUTH_SETTINGS)
class SocialConnectTests(SocialLoginTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login()

    def connect(self, url=GOOGLE_CONNECT_URL, state=None):
        return self.social_login(url, state=state)

    def google_email(self, email):
        return self.google_routes(**{GOOGLE_USERINFO_URL: {
            'sub': '1234567890',
            'email': email,
            'email_verified': True,
        }})

    def test_connects_google_to_the_logged_in_user(self):
        self.mock_provider(self.google_routes())

        response = self.connect()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['connected_providers'], ['google'])
        self.assertTrue(SocialAccount.objects.filter(
            user=self.user, provider='google', provider_user_id='1234567890'
        ).exists())
        self.assertCookieCleared(response, 'oauth_state')

    def test_connects_github_to_the_logged_in_user(self):
        self.mock_provider(self.github_routes())

        response = self.connect(GITHUB_CONNECT_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['connected_providers'], ['github'])

    def test_me_lists_connected_providers(self):
        self.mock_provider(self.google_routes())
        self.connect()

        self.assertEqual(self.client.get(ME_URL).data['connected_providers'], ['google'])

    def test_social_login_works_after_connecting(self):
        self.mock_provider(self.google_routes())
        self.connect()
        self.client.post(LOGOUT_URL)

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['id'], self.user.id)
        self.assertEqual(User.objects.count(), 1)

    def test_email_must_match(self):
        self.mock_provider(self.google_email('someone-else@example.com'))

        response = self.connect()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            'This Google account uses a different email address than your Veelcode account.',
        )
        self.assertFalse(SocialAccount.objects.exists())

    def test_email_match_ignores_case(self):
        self.mock_provider(self.google_email('RYOTA@Example.com'))

        self.assertEqual(self.connect().status_code, 200)

    def test_account_connected_to_another_user_is_refused(self):
        other = self.create_user(username='other', email='other@example.com')
        SocialAccount.objects.create(user=other, provider='google', provider_user_id='1234567890')
        self.mock_provider(self.google_routes())

        response = self.connect()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'], 'This Google account is already connected to another account.'
        )
        self.assertFalse(self.user.social_accounts.exists())

    def test_second_account_from_the_same_provider_is_refused(self):
        SocialAccount.objects.create(user=self.user, provider='google', provider_user_id='old-id')
        self.mock_provider(self.google_routes())

        response = self.connect()

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'], 'Your account already has a Google account connected.'
        )
        self.assertEqual(self.user.social_accounts.count(), 1)

    def test_connecting_the_same_account_twice_is_a_no_op(self):
        self.mock_provider(self.google_routes())

        self.assertEqual(self.connect().status_code, 200)
        self.assertEqual(self.connect().status_code, 200)
        self.assertEqual(SocialAccount.objects.count(), 1)

    def test_wrong_state_is_refused(self):
        self.mock_provider(self.google_routes())
        self.client.get(OAUTH_STATE_URL)

        response = self.connect(state='attacker-state')

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], 'Invalid login state.')
        self.assertFalse(SocialAccount.objects.exists())

    def test_requires_login(self):
        self.client.post(LOGOUT_URL)
        self.mock_provider(self.google_routes())

        self.assertEqual(self.connect().status_code, 401)
        self.assertFalse(SocialAccount.objects.exists())


@override_settings(**OAUTH_SETTINGS)
class SocialDisconnectTests(SocialLoginTestCase):
    def login_password_user_with_google(self):
        user = self.create_user()
        SocialAccount.objects.create(user=user, provider='google', provider_user_id='1234567890')
        self.login()
        return user

    def login_social_only_user(self):
        self.mock_provider(self.google_routes())
        self.social_login(GOOGLE_URL)
        return User.objects.get()

    def test_disconnects_a_provider(self):
        user = self.login_password_user_with_google()

        response = self.client.delete(GOOGLE_CONNECT_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['connected_providers'], [])
        self.assertFalse(user.social_accounts.exists())

    def test_social_login_is_refused_again_after_disconnecting(self):
        self.login_password_user_with_google()
        self.client.delete(GOOGLE_CONNECT_URL)
        self.client.post(LOGOUT_URL)
        self.mock_provider(self.google_routes())

        response = self.social_login(GOOGLE_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'],
            'An account with this email already exists. Log in with your password.',
        )

    def test_not_connected_returns_404(self):
        self.login_password_user_with_google()

        self.assertEqual(self.client.delete(GITHUB_CONNECT_URL).status_code, 404)

    def test_keeps_the_only_sign_in_method_of_a_password_less_account(self):
        user = self.login_social_only_user()

        response = self.client.delete(GOOGLE_CONNECT_URL)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data['detail'], "This is your only way to sign in, so it can't be disconnected."
        )
        self.assertTrue(user.social_accounts.filter(provider='google').exists())

    def test_password_less_account_can_drop_one_of_two_providers(self):
        user = self.login_social_only_user()
        SocialAccount.objects.create(user=user, provider='github', provider_user_id='42')

        response = self.client.delete(GOOGLE_CONNECT_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['connected_providers'], ['github'])

    def test_requires_login(self):
        self.login_password_user_with_google()
        self.client.post(LOGOUT_URL)

        self.assertEqual(self.client.delete(GOOGLE_CONNECT_URL).status_code, 401)
        self.assertEqual(SocialAccount.objects.count(), 1)
