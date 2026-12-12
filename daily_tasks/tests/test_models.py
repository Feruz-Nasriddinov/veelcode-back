from django.db import IntegrityError
from django.forms import inlineformset_factory
from django.test import TestCase

from daily_tasks.admin import ChoiceInlineFormSet
from daily_tasks.models import Choice, DailyTaskAnswer, Question

from .base import DailyTasksTestCase


class ConstraintTests(DailyTasksTestCase):
    def test_one_question_per_domain_per_day(self):
        self.make_question(self.today, domain='frontend')

        with self.assertRaises(IntegrityError):
            Question.objects.create(domain='backend', text='Duplicate', date=self.today)

    def test_only_one_correct_choice_per_question(self):
        with self.assertRaises(IntegrityError):
            Choice.objects.create(question=self.question, text='Also right', is_correct=True, description='x')

    def test_one_answer_per_user_per_question(self):
        DailyTaskAnswer.objects.create(user=self.user, question=self.question, choice=self.wrong, is_correct=False)

        with self.assertRaises(IntegrityError):
            DailyTaskAnswer.objects.create(user=self.user, question=self.question, choice=self.correct, is_correct=True)


ChoiceFormSet = inlineformset_factory(
    Question, Choice, formset=ChoiceInlineFormSet, fields=['text', 'is_correct', 'description'], extra=0,
)


class ChoiceInlineFormSetTests(TestCase):
    def formset(self, *choices):
        data = {'choices-TOTAL_FORMS': str(len(choices)), 'choices-INITIAL_FORMS': '0'}
        for index, (is_correct, delete) in enumerate(choices):
            data[f'choices-{index}-text'] = f'Choice {index}'
            data[f'choices-{index}-description'] = 'Because'
            if is_correct:
                data[f'choices-{index}-is_correct'] = 'on'
            if delete:
                data[f'choices-{index}-DELETE'] = 'on'
        return ChoiceFormSet(data, instance=Question(domain='backend', text='Q'))

    def test_exactly_one_correct_choice_is_valid(self):
        self.assertTrue(self.formset((True, False), (False, False)).is_valid())

    def test_no_correct_choice_is_invalid(self):
        self.assertFalse(self.formset((False, False), (False, False)).is_valid())

    def test_two_correct_choices_are_invalid(self):
        self.assertFalse(self.formset((True, False), (True, False)).is_valid())

    def test_deleted_correct_choice_does_not_count(self):
        self.assertFalse(self.formset((True, True), (False, False)).is_valid())
