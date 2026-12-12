from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from .models import Choice, DailyTaskAnswer, Question


class ChoiceInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        correct = 0
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get('DELETE'):
                continue
            if form.cleaned_data.get('is_correct'):
                correct += 1
        if correct != 1:
            raise ValidationError('A question must have exactly one correct choice.')


class ChoiceInline(admin.TabularInline):
    model = Choice
    formset = ChoiceInlineFormSet
    extra = 4


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['date', 'domain', 'text']
    list_filter = ['domain']
    inlines = [ChoiceInline]


@admin.register(DailyTaskAnswer)
class DailyTaskAnswerAdmin(admin.ModelAdmin):
    list_display = ['user', 'question', 'is_correct', 'created_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
