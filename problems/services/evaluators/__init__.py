from rest_framework.generics import get_object_or_404

from problems.models import Ticket

from .backend import DjangoEvaluator
from .base import ContainerInfraError, score_report
from .devops import DevOpsEvaluator
from .frontend import NextEvaluator, ReactEvaluator

EVALUATORS = {
    ('backend', 'django'): DjangoEvaluator,
    ('backend', 'django rest framework'): DjangoEvaluator,
    ('frontend', 'react'): ReactEvaluator,
    ('frontend', 'next.js'): NextEvaluator,
}

def get_evaluator(ticket):
    if ticket.field == 'devops':
        return DevOpsEvaluator(ticket)
    evaluator_class = EVALUATORS.get((ticket.field, ticket.framework))
    return evaluator_class(ticket) if evaluator_class else None

def evaluate(files, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    evaluator = get_evaluator(ticket)
    if evaluator is None:
        return {'percentage': 0, 'status': 'unsupported'}
    return evaluator.evaluate(files)
