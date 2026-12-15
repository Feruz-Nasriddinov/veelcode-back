from rest_framework import serializers

from problems.serializers import ProblemSerializer

from .models import Submission


class SubmissionSerializer(serializers.ModelSerializer):
    problem = ProblemSerializer(read_only = True)

    class Meta:
        model = Submission
        fields = ['id', 'score', 'problem', 'problem_version', 'status', 'created_at']

class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source = 'user.username', read_only=True)
    language = serializers.CharField(source = 'problem.language', read_only=True)
    framework = serializers.CharField(source = 'problem.framework', read_only=True)
    difficulty = serializers.CharField(source = 'problem.difficulty', read_only=True)
    number_of_done_daily_tasks = serializers.IntegerField(source = 'user.number_of_done_daily_tasks', read_only=True)
    number_of_correct_daily_tasks = serializers.IntegerField(source = 'user.number_of_correct_daily_tasks', read_only=True)

    class Meta:
        model = Submission
        fields = ['id', 'username', 'language', 'framework', 'difficulty', 'score', 'created_at', 'number_of_done_daily_tasks', 'number_of_correct_daily_tasks']