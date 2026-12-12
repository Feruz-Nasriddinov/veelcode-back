from rest_framework import serializers

from .models import Choice, Question


class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ['id', 'text']

class QuestionSerializer(serializers.ModelSerializer):
    choices = ChoiceSerializer(many = True, read_only = True)

    class Meta:
        model = Question
        fields = ['id', 'domain', 'text', 'choices']

class CheckDailyTaskSerializer(serializers.Serializer):
    choice_id = serializers.UUIDField()
