"""
Views для системы расчёта и прогнозирования среднего балла аттестата.

Содержит:
    StudentListView    — список учеников + создание
    StudentDeleteView  — удаление ученика
    StudentDetailView  — страница ученика: таблица, редактирование, прогноз
    GradeUpdateView    — AJAX-сохранение одной оценки (POST → JSON)
"""
from __future__ import annotations

from typing import Any

from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from .models import Grade, Student, Subject
from .services import (
    ForecastOutput,
    SubjectRow,
    build_forecast,
    build_subject_rows,
    compute_overall_avg,
    get_current_term,
    round_grade,
)


# ---------------------------------------------------------------------------
# Список учеников
# ---------------------------------------------------------------------------

class StudentListView(View):
    """
    GET  /    — список всех учеников с их текущим средним баллом.
    POST /    — создать нового ученика (имя из поля «name»).
    """
    template_name: str = "core/student_list.html"

    def get(self, request: HttpRequest) -> HttpResponse:
        students: list[Student] = list(Student.objects.order_by("name"))
        student_data: list[dict[str, Any]] = []
        for stu in students:
            rows = build_subject_rows(stu)
            finals = [r.final_grade for r in rows if r.final_grade is not None]
            avg = compute_overall_avg(finals)
            student_data.append({"student": stu, "avg": avg})

        return render(request, self.template_name, {"student_data": student_data})

    def post(self, request: HttpRequest) -> HttpResponse:
        """Создать нового ученика."""
        name: str = request.POST.get("name", "").strip()
        if name:
            Student.objects.create(name=name)
        return redirect("student_list")


# ---------------------------------------------------------------------------
# Удаление ученика
# ---------------------------------------------------------------------------

class StudentDeleteView(View):
    """POST /students/<pk>/delete/ — удалить ученика."""

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        student: Student = get_object_or_404(Student, pk=pk)
        student.delete()
        return redirect("student_list")


# ---------------------------------------------------------------------------
# Страница ученика
# ---------------------------------------------------------------------------

class StudentDetailView(View):
    """
    GET  /students/<pk>/  — таблица оценок, форма прогноза.
    POST /students/<pk>/  — обработка форм (action=save_grades | forecast).
    """
    template_name: str = "core/student_detail.html"

    def _compute_max_avg(
        self, rows: list[SubjectRow], current_term: int
    ) -> float:
        """
        Максимально достижимый средний: все четверти >= current_term → 5.

        Args:
            rows:         список SubjectRow.
            current_term: текущая четверть.

        Returns:
            Максимальный средний балл.
        """
        max_finals: list[int] = []
        for row in rows:
            values: dict[int, float] = {}
            for t in range(1, 5):
                g = row.grades.get(t)
                if t >= current_term:
                    values[t] = 5.0
                elif g is not None:
                    values[t] = g.value
                else:
                    prev = [values[pt] for pt in range(1, t) if pt in values]
                    values[t] = max(prev) if prev else 3.0
            if values:
                avg_4 = sum(values.values()) / 4
                max_finals.append(round_grade(avg_4))
        return compute_overall_avg(max_finals)

    def _base_context(
        self,
        student: Student,
        forecast: ForecastOutput | None = None,
        desired_avg: str = "",
    ) -> dict[str, Any]:
        """
        Собрать базовый контекст для шаблона student_detail.

        Args:
            student:     объект ученика.
            forecast:    результат прогноза (или None).
            desired_avg: строка с желаемым средним (для сохранения в поле).
        """
        rows: list[SubjectRow] = build_subject_rows(student)
        current_term: int = get_current_term()
        finals: list[int] = [r.final_grade for r in rows if r.final_grade is not None]
        overall_avg: float = compute_overall_avg(finals)
        max_avg: float = self._compute_max_avg(rows, current_term)

        return {
            "student": student,
            "rows": rows,
            "current_term": current_term,
            "overall_avg": overall_avg,
            "max_avg": max_avg,
            "terms": range(1, 5),
            "forecast": forecast,
            "desired_avg": desired_avg,
        }

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        student: Student = get_object_or_404(Student, pk=pk)
        ctx = self._base_context(student)
        return render(request, self.template_name, ctx)

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        """Роутинг по полю action."""
        student: Student = get_object_or_404(Student, pk=pk)
        action: str = request.POST.get("action", "")

        if action == "save_grades":
            return self._handle_save_grades(request, student)
        if action == "forecast":
            return self._handle_forecast(request, student)

        return redirect("student_detail", pk=pk)

    @transaction.atomic
    def _handle_save_grades(
        self, request: HttpRequest, student: Student
    ) -> HttpResponse:
        """
        Сохранить таблицу оценок из формы.

        Ожидаемые поля:
            grade_<subject_id>_<term>      — числовое значение (или пусто → удалить)
            predicted_<subject_id>_<term>  — «1» если прогноз
        """
        subjects: list[Subject] = list(Subject.objects.all())
        for subj in subjects:
            for term in range(1, 5):
                field_name: str = f"grade_{subj.id}_{term}"
                raw: str = request.POST.get(field_name, "").strip()
                if not raw:
                    Grade.objects.filter(
                        student=student, subject=subj, term=term
                    ).delete()
                    continue
                try:
                    value: float = float(raw.replace(",", "."))
                except ValueError:
                    continue
                value = max(2.0, min(5.0, value))
                is_predicted: bool = (
                    request.POST.get(f"predicted_{subj.id}_{term}") == "1"
                )
                Grade.objects.update_or_create(
                    student=student, subject=subj, term=term,
                    defaults={"value": value, "is_predicted": is_predicted},
                )
        return redirect("student_detail", pk=student.pk)

    def _handle_forecast(
        self, request: HttpRequest, student: Student
    ) -> HttpResponse:
        """Рассчитать прогноз и вернуть страницу с результатом."""
        raw: str = request.POST.get("desired_avg", "").strip()
        try:
            desired: float = float(raw.replace(",", "."))
        except ValueError:
            desired = 4.0
        desired = max(2.0, min(5.0, desired))

        forecast: ForecastOutput = build_forecast(student, desired)
        ctx = self._base_context(student, forecast=forecast, desired_avg=raw)
        return render(request, self.template_name, ctx)


# ---------------------------------------------------------------------------
# AJAX — сохранение одной оценки
# ---------------------------------------------------------------------------

class GradeUpdateView(View):
    """
    POST /students/<pk>/grade/

    Принимает (form-data):
        subject_id   — int
        term         — int 1–4
        value        — float 2.0–5.0
        is_predicted — «true» / «false»

    Возвращает JSON:
        { "success": true, "value": 4.32, "is_predicted": false,
          "subject_final": 4, "overall_avg": 4.12, "max_avg": 4.50 }
    """

    def post(self, request: HttpRequest, pk: int) -> JsonResponse:
        student: Student = get_object_or_404(Student, pk=pk)

        try:
            subject_id: int = int(request.POST["subject_id"])
            term: int = int(request.POST["term"])
            value: float = float(
                request.POST["value"].replace(",", ".")
            )
        except (KeyError, ValueError, TypeError):
            return JsonResponse({"error": "Некорректные данные"}, status=400)

        if not (1 <= term <= 4):
            return JsonResponse({"error": "Четверть должна быть 1–4"}, status=400)
        if not (2.0 <= value <= 5.0):
            return JsonResponse({"error": "Оценка должна быть 2.0–5.0"}, status=400)

        subject: Subject = get_object_or_404(Subject, pk=subject_id)
        is_predicted: bool = (
            request.POST.get("is_predicted", "false").lower() == "true"
        )

        with transaction.atomic():
            grade, _ = Grade.objects.update_or_create(
                student=student,
                subject=subject,
                term=term,
                defaults={"value": value, "is_predicted": is_predicted},
            )

        # Пересчёт после сохранения
        rows: list[SubjectRow] = build_subject_rows(student)
        current_term: int = get_current_term()
        finals: list[int] = [r.final_grade for r in rows if r.final_grade is not None]
        overall_avg: float = compute_overall_avg(finals)

        # Итог конкретного предмета
        subj_row = next(
            (r for r in rows if r.subject.id == subject_id), None
        )
        subject_final: int = (
            subj_row.final_grade
            if (subj_row and subj_row.final_grade is not None)
            else 0
        )

        # Максимально возможный
        view = StudentDetailView()
        max_avg: float = view._compute_max_avg(rows, current_term)

        return JsonResponse({
            "success": True,
            "value": grade.value,
            "is_predicted": grade.is_predicted,
            "subject_final": subject_final,
            "overall_avg": overall_avg,
            "max_avg": max_avg,
        })
