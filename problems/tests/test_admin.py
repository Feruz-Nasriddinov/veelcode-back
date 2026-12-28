from django.test import override_settings
from django.urls import reverse

from core.constants import TEST_PASSWORD
from problems.models import TicketFile, UpdateTicket
from users.models import User

from .base import TicketsTestCase


class UpdateTicketAdminActionTests(TicketsTestCase):
    def setUp(self):
        super().setUp()
        admin = User.objects.create_superuser(username='admin', email='admin@example.com', password=TEST_PASSWORD)
        self.client.force_login(admin)
        self.ticket = self.make_ticket()
        self.update = self.make_update(self.ticket, 'Bump x', 'x = 2')

    def make_update(self, ticket, title, new_content):
        ticket_file = TicketFile.objects.create(ticket=ticket, directory='app.py', content='x = 1')
        return UpdateTicket.objects.create(
            title=title, ticket=ticket, ticket_file=ticket_file, new_content=new_content
        )

    def run_action(self, action, *updates):
        return self.client.post(
            reverse('admin:problems_updateticket_changelist'),
            {'action': action, '_selected_action': [str(u.id) for u in updates or [self.update]]},
            follow=True,
        )

    def test_accept_action_applies_the_update(self):
        self.run_action('accept_selected')

        self.update.refresh_from_db()
        self.update.ticket_file.refresh_from_db()
        self.ticket.refresh_from_db()
        self.assertEqual(self.update.status, 'accepted')
        self.assertEqual(self.update.ticket_file.content, 'x = 2')
        self.assertEqual(self.ticket.version, 2)

    def test_reject_action_leaves_the_file_alone(self):
        self.run_action('reject_selected')

        self.update.refresh_from_db()
        self.update.ticket_file.refresh_from_db()
        self.assertEqual(self.update.status, 'rejected')
        self.assertEqual(self.update.ticket_file.content, 'x = 1')

    @override_settings(TICKET_MAX_TOTAL_CHARS=10)
    def test_an_update_over_the_size_limit_is_reported_and_the_rest_still_apply(self):
        too_big = self.make_update(self.make_ticket(title='Other'), 'Grow it', 'x = 123456789')

        response = self.run_action('accept_selected', self.update, too_big)

        self.assertContains(response, 'Grow it: A ticket can hold at most 10 characters of files')
        too_big.refresh_from_db()
        self.update.refresh_from_db()
        self.assertEqual(too_big.status, 'pending')
        self.assertEqual(self.update.status, 'accepted')
