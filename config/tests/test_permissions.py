from django.test import SimpleTestCase
from django.urls import get_resolver
from rest_framework.permissions import IsAdminUser, IsAuthenticated

PUBLIC_VIEWS = {
    'SignupView',
    'LoginView',
    'SocialLoginView',
    'OAuthStateView',
    'RefreshView',
    'LogoutView',
    'CsrfView',
}


def api_views(patterns):
    for pattern in patterns:
        if hasattr(pattern, 'url_patterns'):
            yield from api_views(pattern.url_patterns)
        else:
            view = getattr(pattern.callback, 'cls', None)
            if view is not None:
                yield view


class PermissionTests(SimpleTestCase):
    def test_only_expected_views_are_public(self):
        public = {
            view.__name__
            for view in api_views(get_resolver().url_patterns)
            if not {IsAuthenticated, IsAdminUser} & set(view.permission_classes)
        }
        self.assertEqual(public, PUBLIC_VIEWS)
