from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import User
from users.views import get_user_tz

from .models import DailyTaskAnswer, Question
from .serializers import CheckDailyTaskSerializer, QuestionSerializer


def user_today(user):
    return timezone.localdate(timezone=get_user_tz(user))


class DailyTaskView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = 'daily-task'

    def get(self, request, day):
        try:
            requested_day = date.fromisoformat(day)
        except ValueError:
            return Response({'message': 'Date must be in YYYY-MM-DD format'}, status=status.HTTP_400_BAD_REQUEST)

        questions = []
        if requested_day <= user_today(request.user):
            questions = Question.objects.filter(date=requested_day).prefetch_related('choices').order_by('domain')

        if not questions:
            return Response({'message': 'No daily tasks found for this date'}, status=status.HTTP_404_NOT_FOUND)

        return Response(QuestionSerializer(questions, many=True).data)


class DailyTaskAnswerView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = 'daily-task'

    def post(self, request, question_id):
        question = get_object_or_404(Question, id=question_id, date__lte=user_today(request.user))

        serializer = CheckDailyTaskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        choice = question.choices.filter(id=serializer.validated_data['choice_id']).first()
        if choice is None:
            return Response({'message': 'Choice does not belong to this question'}, status=status.HTTP_400_BAD_REQUEST)

        correct_choice = question.choices.filter(is_correct=True).first()
        if correct_choice is None:
            return Response({'message': 'This daily task is not available'}, status=status.HTTP_404_NOT_FOUND)

        counters = {'number_of_done_daily_tasks': F('number_of_done_daily_tasks') + 1}
        if choice.is_correct:
            counters['number_of_correct_daily_tasks'] = F('number_of_correct_daily_tasks') + 1

        try:
            with transaction.atomic():
                DailyTaskAnswer.objects.create(
                    user=request.user,
                    question=question,
                    choice=choice,
                    is_correct=choice.is_correct,
                )
                User.objects.filter(id=request.user.id).update(**counters)
        except IntegrityError:
            return Response({'message': 'You have already answered this daily task'}, status=status.HTTP_409_CONFLICT)

        return Response({
            'message': 'correct' if choice.is_correct else 'incorrect',
            'description': choice.description,
            'correct_choice_id': correct_choice.id,
            'correct_description': correct_choice.description,
        }, status=status.HTTP_200_OK)
