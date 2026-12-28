from rest_framework import generics, status
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.paginators import HistoryPagination
from problems.models import Ticket, TicketFile, UpdateTicket
from problems.serializers import (
    TicketFilesUploadSerializer,
    TicketFileUploadSerializer,
    TicketSerializer,
    UpdateTicketReadSerializer,
    UpdateTicketSerializer,
)

from .services import add_ticket_files


class UploadTicketView(APIView):
    throttle_scope = 'upload-ticket'

    def post(self, request):
        serializer = TicketSerializer(data = request.data)
        serializer.is_valid(raise_exception=True)

        serializer.save(status='pending', created_by = request.user)

        return Response(serializer.data, status=status.HTTP_201_CREATED)

class UploadTicketDetailView(APIView):
    throttle_scope = 'upload-files'

    def post(self, request, ticket_id):

        ticket = get_object_or_404(Ticket, id = ticket_id, created_by = request.user)

        if ticket.status != 'pending':
            return Response({"message": 'Cannot make changes to the accepted/rejected tickets'}, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = TicketFilesUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        files = add_ticket_files(ticket.id, serializer.validated_data)

        return Response(TicketFileUploadSerializer(files, many=True).data, status=status.HTTP_201_CREATED)

class UpdateUploadedTicketView(APIView):
    throttle_scope = 'update-ticket'

    def post(self, request, ticket_file_id):
        ticket_file = get_object_or_404(TicketFile, id = ticket_file_id, ticket__created_by = request.user)

        serializer = UpdateTicketSerializer(data = request.data)
        serializer.is_valid(raise_exception=True)

        serializer.save(ticket = ticket_file.ticket, ticket_file = ticket_file)

        return Response({'message': 'Updates saved'}, status=status.HTTP_201_CREATED)

class UpdatesHistoryView(generics.ListAPIView):
    serializer_class = UpdateTicketReadSerializer
    pagination_class = HistoryPagination
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'updates-history'

    def get_queryset(self):
        return UpdateTicket.objects.filter(ticket__created_by = self.request.user).select_related('ticket', 'ticket_file').order_by('-created_at', '-id')