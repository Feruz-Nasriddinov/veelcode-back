import uuid

from django.utils import timezone

from core.constants import TEST_PASSWORD
from problems.models import Ticket, TicketFile, UpdateTicket
from users.models import User

from .base import UploaderTestCase


class UpdateUploadedTicketViewTests(UploaderTestCase):
    def setUp(self):
        super().setUp()
        self.ticket = Ticket.objects.create(
            title='Fix the cache', description='A broken cache layer',
            difficulty='medium', status='pending', created_by=self.user,
            field='backend', language='python', framework='django',
        )
        self.ticket_file = TicketFile.objects.create(
            ticket=self.ticket, directory='app/views.py', content='x = 1'
        )

    def other_users_file(self):
        other = User.objects.create_user(
            username='other', email='other@example.com', password=TEST_PASSWORD
        )
        theirs = Ticket.objects.create(
            title='Theirs', description='x', difficulty='easy',
            status='pending', created_by=other,
            field='backend', language='python', framework='django',
        )
        return TicketFile.objects.create(ticket=theirs, directory='app/models.py', content='y = 2')

    def test_requires_authentication(self):
        self.client.force_authenticate(None)

        response = self.client.post(
            self.update_url(self.ticket_file.id), {'title': 'Bump x', 'new_content': 'x = 2'}, format='json'
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(UpdateTicket.objects.count(), 0)

    def test_records_an_update_for_your_own_file(self):
        response = self.client.post(
            self.update_url(self.ticket_file.id), {'title': 'Bump x', 'new_content': 'x = 2'}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data, {'message': 'Updates saved'})
        update = UpdateTicket.objects.get()
        self.assertEqual(update.ticket, self.ticket)
        self.assertEqual(update.ticket_file, self.ticket_file)
        self.assertEqual(update.title, 'Bump x')
        self.assertEqual(update.new_content, 'x = 2')

    def test_original_file_is_not_changed_until_the_update_is_reviewed(self):
        self.client.post(
            self.update_url(self.ticket_file.id), {'title': 'Bump x', 'new_content': 'x = 2'}, format='json'
        )

        self.ticket_file.refresh_from_db()
        self.assertEqual(self.ticket_file.content, 'x = 1')

    def test_files_of_an_accepted_ticket_can_get_an_update(self):
        self.ticket.status = 'accepted'
        self.ticket.save(update_fields=['status'])

        response = self.client.post(
            self.update_url(self.ticket_file.id), {'title': 'Bump x', 'new_content': 'x = 2'}, format='json'
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(UpdateTicket.objects.get().status, 'pending')

    def test_content_that_is_not_valid_text_is_rejected(self):
        response = self.client.post(
            self.update_url(self.ticket_file.id),
            '{"title": "Bump x", "new_content": "\\ud800"}',
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('new_content', response.data)
        self.assertEqual(UpdateTicket.objects.count(), 0)

    def test_cannot_update_someone_elses_file(self):
        theirs = self.other_users_file()

        response = self.client.post(
            self.update_url(theirs.id), {'title': 'Bump x', 'new_content': 'import os'}, format='json'
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(UpdateTicket.objects.count(), 0)

    def test_body_cannot_redirect_the_update_to_another_file(self):
        theirs = self.other_users_file()

        self.client.post(
            self.update_url(self.ticket_file.id),
            {'title': 'Bump x', 'new_content': 'x = 2', 'ticket_file': theirs.id, 'ticket': str(theirs.ticket.id)},
            format='json',
        )

        update = UpdateTicket.objects.get()
        self.assertEqual(update.ticket_file, self.ticket_file)
        self.assertEqual(update.ticket, self.ticket)

    def test_body_cannot_set_created_at(self):
        before = timezone.now()

        self.client.post(
            self.update_url(self.ticket_file.id),
            {'title': 'Bump x', 'new_content': 'x = 2', 'created_at': '2020-01-01T00:00:00Z'},
            format='json',
        )

        self.assertGreaterEqual(UpdateTicket.objects.get().created_at, before)

    def test_unknown_file_is_404(self):
        response = self.client.post(
            self.update_url(uuid.uuid4()), {'title': 'Bump x', 'new_content': 'x = 2'}, format='json'
        )

        self.assertEqual(response.status_code, 404)

    def test_missing_new_content_is_rejected(self):
        response = self.client.post(
            self.update_url(self.ticket_file.id), {'title': 'Bump x'}, format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(UpdateTicket.objects.count(), 0)

    def test_missing_title_is_rejected(self):
        response = self.client.post(
            self.update_url(self.ticket_file.id), {'new_content': 'x = 2'}, format='json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('title', response.data)
        self.assertEqual(UpdateTicket.objects.count(), 0)
