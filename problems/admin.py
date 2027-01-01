from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from uploader.services import accept_update, reject_update

from .models import Ticket, PullRequest, TicketFile, UpdateTicket

admin.site.register(Ticket)
admin.site.register(TicketFile)
admin.site.register(PullRequest)


@admin.register(UpdateTicket)
class UpdateTicketAdmin(admin.ModelAdmin):
    list_display = ['title', 'ticket', 'ticket_file', 'status', 'created_at']
    readonly_fields = ['status', 'new_content']
    actions = ['accept_selected', 'reject_selected']

    @admin.action(description='Accept selected updates')
    def accept_selected(self, request, queryset):
        for update in queryset:
            try:
                accept_update(update.id)
            except ValidationError as error:
                self.message_user(request, f'{update.title}: {error.message}', messages.ERROR)

    @admin.action(description='Reject selected updates')
    def reject_selected(self, request, queryset):
        for update in queryset:
            reject_update(update.id)
