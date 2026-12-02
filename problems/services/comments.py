from datetime import timedelta

from django.conf import settings
from django.db.models import Exists, OuterRef
from django.utils import timezone

from problems.models import Comment, Like


def comments_for_viewer(user):
    return Comment.objects.select_related('user').annotate(
        liked_by_me=Exists(
            Like.objects.filter(comment=OuterRef('pk'), user=user)
        )
    )


def delete_rejected_problem_comments():
    cutoff = timezone.now() - timedelta(days=settings.REJECTED_PROBLEM_COMMENTS_KEEP_DAYS)
    _, deleted = Comment.objects.filter(
        problem__status='rejected', problem__rejected_at__lte=cutoff
    ).delete()
    return deleted.get('problems.Comment', 0)
