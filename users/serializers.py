from rest_framework import serializers

from problems.serializers import TicketSerializer

from .models import Submission, User


class UserStatsSerializer(serializers.ModelSerializer):
    average_score = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'number_of_done_daily_tasks', 'number_of_correct_daily_tasks', 'average_score']

    def get_average_score(self, obj):
        avg = self.context['average_score']
        return round(avg, 2) if avg is not None else None

class SubmissionSerializer(serializers.ModelSerializer):
    ticket = TicketSerializer(read_only = True)

    class Meta:
        model = Submission
        fields = ['id', 'ticket_score', 'code_review_score', 'ticket', 'ticket_version', 'status', 'created_at']

class SubmissionHistorySerializer(serializers.ModelSerializer):
    language = serializers.CharField(source = 'ticket.language', read_only=True)
    framework = serializers.CharField(source = 'ticket.framework', read_only=True)
    difficulty = serializers.CharField(source = 'ticket.difficulty', read_only=True)

    class Meta:
        model = Submission
        fields = ['id', 'language', 'framework', 'difficulty', 'ticket_score', 'created_at', 'code_review_score']