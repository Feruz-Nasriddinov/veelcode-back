from rest_framework import serializers

from problems.serializers import ProblemSerializer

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
    problem = ProblemSerializer(read_only = True)

    class Meta:
        model = Submission
        fields = ['id', 'problem_score', 'code_review_score', 'problem', 'problem_version', 'status', 'created_at']

class SubmissionHistorySerializer(serializers.ModelSerializer):
    language = serializers.CharField(source = 'problem.language', read_only=True)
    framework = serializers.CharField(source = 'problem.framework', read_only=True)
    difficulty = serializers.CharField(source = 'problem.difficulty', read_only=True)

    class Meta:
        model = Submission
        fields = ['id', 'language', 'framework', 'difficulty', 'score', 'created_at']