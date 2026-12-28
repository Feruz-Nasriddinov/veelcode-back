from django.urls import path

from .views import (
    UpdatesHistoryView,
    UpdateUploadedTicketView,
    UploadTicketDetailView,
    UploadTicketView,
)

urlpatterns = [
    path('uploader/ticket/', UploadTicketView.as_view()),
    path('uploader/ticket/<uuid:ticket_id>/content/', UploadTicketDetailView.as_view()),
    path('uploader/content/<uuid:ticket_file_id>/update/', UpdateUploadedTicketView.as_view()),
    path('uploader/history/', UpdatesHistoryView.as_view()),
]