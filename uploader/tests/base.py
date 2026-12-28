from django.core.cache import cache
from django.test import TestCase

from config.testing import SecureAPIClient
from core.constants import TEST_PASSWORD
from users.models import User

UPLOAD_URL = '/api/uploader/ticket/'


class UploaderTestCase(TestCase):
    client_class = SecureAPIClient

    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = User.objects.create_user(
            username='ryota', email='ryota@example.com', password=TEST_PASSWORD
        )
        self.client.force_authenticate(self.user)

    def payload(self, **overrides):
        data = {
            'title': 'Fix the cache',
            'description': 'A broken cache layer',
            'difficulty': 'medium',
            'field': 'backend',
            'language': 'python',
            'framework': 'django',
            'source': 'https://github.com/acme/cache-service',
        }
        data.update(overrides)
        return data

    def files_url(self, ticket_id):
        return f'/api/uploader/ticket/{ticket_id}/content/'

    def update_url(self, ticket_file_id):
        return f'/api/uploader/content/{ticket_file_id}/update/'
