from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from uploader.services import accept_update, reject_update

from .models import Problem, ProblemFile, UpdateProblem

admin.site.register(Problem)
admin.site.register(ProblemFile)


@admin.register(UpdateProblem)
class UpdateProblemAdmin(admin.ModelAdmin):
    list_display = ['title', 'problem', 'problem_file', 'status', 'created_at']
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
