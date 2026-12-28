import uuid

from problems.models import TicketFile

from .base import TicketsTestCase


class TicketModelTests(TicketsTestCase):
    def test_str(self):
        ticket = self.make_ticket()

        self.assertEqual(str(ticket), 'Fix the cache-medium')

    def test_id_is_a_uuid_by_default(self):
        ticket = self.make_ticket()

        self.assertIsInstance(ticket.id, uuid.UUID)

    def test_time_required_defaults_to_0(self):
        ticket = self.make_ticket()

        self.assertEqual(ticket.time_required, 0)

    def test_creator_is_protected_from_deletion(self):
        from django.db.models import ProtectedError

        self.make_ticket()

        with self.assertRaises(ProtectedError):
            self.user.delete()

    def test_field_language_and_framework_are_stored(self):
        ticket = self.make_ticket(
            field='frontend', language='typescript', framework='react'
        )
        ticket.refresh_from_db()

        self.assertEqual(ticket.field, 'frontend')
        self.assertEqual(ticket.language, 'typescript')
        self.assertEqual(ticket.framework, 'react')

    def test_a_value_outside_the_choices_is_rejected(self):
        from django.core.exceptions import ValidationError

        ticket = self.make_ticket(field='mobile')

        with self.assertRaises(ValidationError):
            ticket.full_clean()

    def test_ticket_file_str_and_cascade(self):
        ticket = self.make_ticket()
        pf = TicketFile.objects.create(ticket=ticket, directory='app/views.py', content='x = 1')

        self.assertEqual(str(pf), 'Fix the cache-app/views.py')

        ticket.delete()
        self.assertEqual(TicketFile.objects.count(), 0)

    def test_rejecting_a_ticket_records_when(self):
        ticket = self.make_ticket()

        ticket.status = 'rejected'
        ticket.save(update_fields=['status'])

        ticket.refresh_from_db()
        self.assertIsNotNone(ticket.rejected_at)

    def test_saving_a_rejected_ticket_again_keeps_the_rejection_time(self):
        ticket = self.make_ticket(status='rejected')
        rejected_at = ticket.rejected_at

        ticket.title = 'Renamed'
        ticket.save()

        ticket.refresh_from_db()
        self.assertEqual(ticket.rejected_at, rejected_at)

    def test_moving_a_ticket_out_of_rejected_clears_the_rejection_time(self):
        ticket = self.make_ticket(status='rejected')

        ticket.status = 'accepted'
        ticket.save(update_fields=['status'])

        ticket.refresh_from_db()
        self.assertIsNone(ticket.rejected_at)
