"""
URL маршруты приложения core.
"""

from django.urls import path

from . import views

urlpatterns = [
    # Главная: список учеников (GET) + создание (POST)
    path("", views.StudentListView.as_view(), name="student_list"),
    # Страница ученика (GET) + формы save_grades/forecast (POST)
    path(
        "students/<int:pk>/", views.StudentDetailView.as_view(), name="student_detail"
    ),
    # Удаление ученика
    path(
        "students/<int:pk>/delete/",
        views.StudentDeleteView.as_view(),
        name="student_delete",
    ),
    # AJAX: сохранение одной оценки → JSON
    path(
        "students/<int:pk>/grade/", views.GradeUpdateView.as_view(), name="grade_update"
    ),
]
