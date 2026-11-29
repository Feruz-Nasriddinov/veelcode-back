from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Length
from rest_framework import serializers

from problems.models import Problem, ProblemFile, UpdateProblem
from problems.serializers import path_collisions, printable


@transaction.atomic
def add_problem_files(problem, files):
    problem = Problem.objects.select_for_update().get(id=problem.id)
    stored = dict(problem.files.values_list('directory', Length('content')))

    if len(stored) + len(files) > settings.PROBLEM_MAX_FILES:
        raise serializers.ValidationError(
            {'message': f'A problem can have at most {settings.PROBLEM_MAX_FILES} files'}
        )
    new_chars = sum(len(file['content']) for file in files.values())
    if sum(stored.values()) + new_chars > settings.PROBLEM_MAX_TOTAL_CHARS:
        raise serializers.ValidationError(
            {'message': f'A problem can hold at most {settings.PROBLEM_MAX_TOTAL_CHARS} characters of files'}
        )

    errors = {}
    for path in path_collisions(stored.keys() | files.keys()) & files.keys():
        errors[printable(path)] = ['A file and a folder cannot share the same path.']
    for path in stored.keys() & files.keys():
        errors[printable(path)] = ['A file with this path already exists.']
    if errors:
        raise serializers.ValidationError(errors)

    return ProblemFile.objects.bulk_create(
        ProblemFile(problem=problem, directory=path, **file) for path, file in files.items()
    )

@transaction.atomic
def accept_update(update_id):
    update = UpdateProblem.objects.select_for_update().select_related('problem_file').get(id=update_id)
    if update.status != 'pending':
        return
    Problem.objects.select_for_update().get(id=update.problem_id)

    problem_file = update.problem_file
    other_chars = ProblemFile.objects.filter(problem_id=update.problem_id).exclude(id=problem_file.id).aggregate(
        total=Sum(Length('content'))
    )['total'] or 0
    if other_chars + len(update.new_content) > settings.PROBLEM_MAX_TOTAL_CHARS:
        raise ValidationError(f'A problem can hold at most {settings.PROBLEM_MAX_TOTAL_CHARS} characters of files')
    
    problem_file.content = update.new_content
    problem_file.save(update_fields=['content'])
    update.status = 'accepted'
    update.save(update_fields=['status'])
    UpdateProblem.objects.filter(problem_file_id=problem_file.id, status='pending').exclude(id=update.id).update(
        status='rejected'
    )
    Problem.objects.filter(id=update.problem_id).update(version=F('version') + 1)

def reject_update(update_id):
    UpdateProblem.objects.filter(id=update_id, status='pending').update(status='rejected')
