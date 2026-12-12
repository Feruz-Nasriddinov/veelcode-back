from django.urls import path

from .views import DailyTaskAnswerView, DailyTaskView

urlpatterns = [
    path('<uuid:question_id>/answer/', DailyTaskAnswerView.as_view()),
    path('<str:day>/', DailyTaskView.as_view()),
]
