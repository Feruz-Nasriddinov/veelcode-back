from django.urls import path

from .views import (
    CommentDeleteView,
    CommentPatchView,
    CommentView,
    LikeView,
    SubmissionDetailView,
    SubmissionHistoryView,
    SubmitView,
    TicketDetailView,
    TicketListView,
    UnlikeView,
)

urlpatterns = [
    path('tickets/', TicketListView.as_view()),
    path('tickets/<uuid:ticket_id>/', TicketDetailView.as_view()),
    path('tickets/<uuid:ticket_id>/submit/', SubmitView.as_view()),
    path('tickets/<uuid:submission_id>/score/', SubmissionDetailView.as_view()),
    path('tickets/history/', SubmissionHistoryView.as_view()),
    path('tickets/<uuid:ticket_id>/comments/', CommentView.as_view()),
    path('comments/<uuid:comment_id>/edit/', CommentPatchView.as_view()),
    path('comments/<uuid:comment_id>/delete/', CommentDeleteView.as_view()),
    path('comments/<uuid:comment_id>/like/', LikeView.as_view()),
    path('comments/<uuid:comment_id>/unlike/', UnlikeView.as_view()),
]
