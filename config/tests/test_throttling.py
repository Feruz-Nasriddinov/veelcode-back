from django.conf import settings
from django.test import SimpleTestCase
from django.urls import URLResolver, get_resolver


def routed_views(patterns):
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from routed_views(pattern.url_patterns)
        elif hasattr(pattern.callback, 'view_class'):
            yield pattern.callback.view_class


class ThrottleScopeTests(SimpleTestCase):
    def test_every_routed_throttle_scope_has_a_rate(self):
        scopes = {
            view.throttle_scope
            for view in routed_views(get_resolver().url_patterns)
            if getattr(view, 'throttle_scope', None)
        }

        self.assertIn('submit', scopes)
        self.assertEqual(scopes - settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'].keys(), set())
