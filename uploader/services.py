from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Length
from rest_framework import serializers
from rest_framework.generics import get_object_or_404

from problems.models import Ticket, TicketFile, UpdateTicket
from problems.serializers import path_collisions, printable


@transaction.atomic
def add_ticket_files(ticket_id, files):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    stored = dict(ticket.files.values_list('directory', Length('content')))

    if len(stored) + len(files) > settings.TICKET_MAX_FILES:
        raise serializers.ValidationError(
            {'message': f'A ticket can have at most {settings.TICKET_MAX_FILES} files'}
        )
    new_chars = sum(len(file['content']) for file in files.values())
    if sum(stored.values()) + new_chars > settings.TICKET_MAX_TOTAL_CHARS:
        raise serializers.ValidationError(
            {'message': f'A ticket can hold at most {settings.TICKET_MAX_TOTAL_CHARS} characters of files'}
        )

    errors = {}
    for path in path_collisions(stored.keys() | files.keys()) & files.keys():
        errors[printable(path)] = ['A file and a folder cannot share the same path.']
    for path in stored.keys() & files.keys():
        errors[printable(path)] = ['A file with this path already exists.']
    if errors:
        raise serializers.ValidationError(errors)

    return TicketFile.objects.bulk_create(
        TicketFile(ticket=ticket, directory=path, **file) for path, file in files.items()
    )

@transaction.atomic
def accept_update(update_id):
    update = UpdateTicket.objects.select_for_update().select_related('ticket_file').get(id=update_id)
    if update.status != 'pending':
        return
    Ticket.objects.select_for_update().get(id=update.ticket_id)

    ticket_file = update.ticket_file
    other_chars = TicketFile.objects.filter(ticket_id=update.ticket_id).exclude(id=ticket_file.id).aggregate(
        total=Sum(Length('content'))
    )['total'] or 0
    if other_chars + len(update.new_content) > settings.TICKET_MAX_TOTAL_CHARS:
        raise ValidationError(f'A ticket can hold at most {settings.TICKET_MAX_TOTAL_CHARS} characters of files')
    
    ticket_file.content = update.new_content
    ticket_file.save(update_fields=['content'])
    update.status = 'accepted'
    update.save(update_fields=['status'])
    UpdateTicket.objects.filter(ticket_file_id=ticket_file.id, status='pending').exclude(id=update.id).update(
        status='rejected'
    )
    Ticket.objects.filter(id=update.ticket_id).update(version=F('version') + 1)

def reject_update(update_id):
    UpdateTicket.objects.filter(id=update_id, status='pending').update(status='rejected')
