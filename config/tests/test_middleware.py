from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from config.middleware import OriginSecretMiddleware


class OriginSecretMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.middleware = OriginSecretMiddleware(lambda request: HttpResponse(status=200))

    def get(self, headers=None):
        return self.middleware(RequestFactory().get('/api/problems/', headers=headers))

    def test_middleware_is_installed_first(self):
        self.assertEqual(settings.MIDDLEWARE[0], 'config.middleware.OriginSecretMiddleware')

    @override_settings(ORIGIN_SECRET='')
    def test_allows_any_request_when_no_secret_is_configured(self):
        self.assertEqual(self.get().status_code, 200)

    @override_settings(ORIGIN_SECRET='s3cret')
    def test_allows_request_with_matching_secret(self):
        self.assertEqual(self.get({'x-origin-secret': 's3cret'}).status_code, 200)

    @override_settings(ORIGIN_SECRET='s3cret')
    def test_rejects_request_with_missing_or_wrong_secret(self):
        self.assertEqual(self.get().status_code, 403)
        self.assertEqual(self.get({'x-origin-secret': 'wrong'}).status_code, 403)
        self.assertEqual(self.get({'x-origin-secret': 'sécret'}).status_code, 403)
