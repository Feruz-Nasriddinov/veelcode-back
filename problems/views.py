from collections.abc import Mapping
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, F, Prefetch
from django.utils import timezone
from kombu.exceptions import OperationalError
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView, get_object_or_404
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.paginators import CommentPagination, HistoryPagination, TicketPagination
from users.models import Submission
from users.serializers import SubmissionSerializer

from .models import Comment, Like, PullRequest, Ticket, TicketFile
from .serializers import (
    PRAnswerSerializer,
    ReadCommentSerializer,
    SubmissionFilesSerializer,
    TicketSerializer,
    TicketWithFilesAndPullRequestsSerializer,
    WriteAndPatchCommentSerializer,
)
from .services.comments import comments_for_viewer
from .tasks import evaluate_tasks


class TicketListView(APIView):
    throttle_scope = 'send-tickets'

    def get(self, request):

        tickets = Ticket.objects.filter(status='accepted').order_by('-submission_count')

        paginator = TicketPagination()

        page = paginator.paginate_queryset(
            tickets, 
            request,
            view=self
        )

        serializer = TicketSerializer(page, many=True)

        return paginator.get_paginated_response(serializer.data)

class TicketDetailView(APIView):
    throttle_scope = 'send-content'

    def get(self, request, ticket_id):

        visible_files = TicketFile.objects.filter(is_hidden=False)

        ticket = get_object_or_404(
            Ticket.objects.prefetch_related(
                Prefetch('files', queryset=visible_files),
                Prefetch(
                    'pull_requests',
                    queryset=PullRequest.objects.prefetch_related(
                        Prefetch('pr_files', queryset=visible_files)
                    ),
                ),
            ).annotate(comment_count=Count('comments')),
            id=ticket_id,
            status='accepted',
        )

        serializer = TicketWithFilesAndPullRequestsSerializer(ticket)

        return Response(serializer.data)

class SubmitView(APIView):
    throttle_scope = 'submit'

    def post(self, request, ticket_id):

        ticket = get_object_or_404(Ticket.objects.prefetch_related('pull_requests'), id = ticket_id)

        if ticket.status != 'accepted':
            return Response({'message': 'Cannot submit on pending and rejected tickets'}, status=status.HTTP_400_BAD_REQUEST)

        if not isinstance(request.data, Mapping):
            return Response({'message': 'Request body must be an object'}, status=status.HTTP_400_BAD_REQUEST)

        if ticket.is_code_review:
            serializer = PRAnswerSerializer(data=request.data.get('code_review'), many=True)
            serializer.is_valid(raise_exception=True)
            answers = serializer.validated_data

            pull_requests = ticket.pull_requests.all()
            answers_by_id = {a['id']: a['is_mergeable'] for a in answers}
            expected_ids = {pr.id for pr in pull_requests}

            if len(answers) != len(pull_requests) or set(answers_by_id) != expected_ids:
                return Response({'message': 'Answer each pull request exactly once'}, status=status.HTTP_400_BAD_REQUEST)

            correct_num = sum(answers_by_id[pr.id] == pr.is_mergeable for pr in pull_requests)

            with transaction.atomic():
                submission = Submission.objects.create(
                    user=request.user,
                    ticket=ticket,
                    ticket_score=None,
                    code_review_score=correct_num,#NOTE: the score should be displayed as 2/3 or something like this depending on how many prs are in a ticket not as a percentage
                    ticket_version=ticket.version,
                    status='done',
                )
                Ticket.objects.filter(id=ticket.id).update(
                    submission_count=F('submission_count') + 1
                )

            return Response(SubmissionSerializer(submission).data, status=status.HTTP_201_CREATED)

        serializer = SubmissionFilesSerializer(data=request.data.get('files'))#NOTE: client request's json form should change and send 2 keys with each containing dicts
        serializer.is_valid(raise_exception=True)

        recent_pending = Submission.objects.filter(
            status='pending',
            created_at__gte=timezone.now() - timedelta(seconds=settings.SUBMISSION_PENDING_WINDOW_SECONDS),
        )
        if (
            recent_pending.filter(user=request.user).count() >= settings.SUBMISSION_MAX_PENDING_PER_USER
            or recent_pending.count() >= settings.SUBMISSION_MAX_PENDING_GLOBAL
        ):
            return Response(
                {'message': 'Too many submissions are being evaluated, try again shortly'},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        submission = Submission.objects.create(
            ticket = ticket,
            user = request.user,
        )
        
        try:
            evaluate_tasks.apply_async(
                args=[submission.id, serializer.validated_data],
                time_limit = ticket.time_required + 20,#NOTE: This part is incomplete and should not be shipped to prod with users unless tested!
                soft_time_limit = ticket.time_required + 10,
            )
        except OperationalError:
            submission.delete()
            return Response(
                {'message': 'Evaluation queue is unavailable, try again shortly'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        
        Ticket.objects.filter(id = ticket_id).update(submission_count = F('submission_count') + 1)

        return Response({'submission_id': submission.id, 'status': 'pending'}, status=status.HTTP_202_ACCEPTED)

class SubmissionDetailView(RetrieveAPIView):
    serializer_class = SubmissionSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'submit-details'
    lookup_field = 'id'
    lookup_url_kwarg = 'submission_id'

    def get_queryset(self):
        return Submission.objects.filter(user = self.request.user)

class SubmissionHistoryView(ListAPIView):
    serializer_class = SubmissionSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'history'
    pagination_class = HistoryPagination

    def get_queryset(self):
        return Submission.objects.filter(user = self.request.user).select_related('ticket').order_by('-created_at', '-id')

class CommentView(APIView):
    throttle_scope = 'comment'

    def get_throttles(self):
        if self.request.method == 'GET':
            self.throttle_scope = 'comments-read'

        return super().get_throttles()

    def get(self, request, ticket_id):
        ticket = get_object_or_404(Ticket, id = ticket_id, status = 'accepted')

        comments = comments_for_viewer(request.user).filter(ticket = ticket)

        paginator = CommentPagination()

        page = paginator.paginate_queryset(comments, request, view=self)

        serializer = ReadCommentSerializer(page, many=True)

        return paginator.get_paginated_response(serializer.data)

    def post(self, request, ticket_id):
        ticket = get_object_or_404(Ticket, id = ticket_id, status = 'accepted')

        serializer = WriteAndPatchCommentSerializer(data = request.data)
        serializer.is_valid(raise_exception=True)

        comment = serializer.save(user = request.user, ticket = ticket)

        return Response(ReadCommentSerializer(comment).data, status=status.HTTP_201_CREATED)

class CommentPatchView(APIView):
    throttle_scope = 'comment'

    def patch(self, request, comment_id):
        comment = get_object_or_404(
            comments_for_viewer(request.user), id = comment_id, user = request.user, ticket__status = 'accepted'
        )

        serializer = WriteAndPatchCommentSerializer(comment, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        comment = serializer.save()

        return Response(ReadCommentSerializer(comment).data, status=status.HTTP_200_OK)

class CommentDeleteView(APIView):
    throttle_scope = 'comment'

    def delete(self, request, comment_id):

        comment = get_object_or_404(Comment, id = comment_id, user = request.user)
        comment.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)

class LikeView(APIView):
    throttle_scope = 'like'

    def post(self, request, comment_id):
        comment = get_object_or_404(Comment, id = comment_id, ticket__status = 'accepted')

        with transaction.atomic():
            _ , created = Like.objects.get_or_create(
                user = request.user,
                comment = comment
            )

            if created:
                Comment.objects.filter(id = comment_id).update(like_count = F('like_count') + 1)

            comment.refresh_from_db(fields=['like_count'])

        return Response({'liked': True, 'like_count': comment.like_count}, status=status.HTTP_200_OK)

class UnlikeView(APIView):
    throttle_scope = 'unlike'

    def delete(self, request, comment_id):

        comment = get_object_or_404(Comment, id = comment_id, ticket__status = 'accepted')

        with transaction.atomic():
            deleted , _ = Like.objects.filter(
                user = request.user,
                comment = comment
            ).delete()

            if deleted:
                Comment.objects.filter(id = comment_id).update(like_count = F('like_count') - 1)

            comment.refresh_from_db(fields=['like_count'])

        return Response({'liked': False, 'like_count': comment.like_count}, status=status.HTTP_200_OK)
