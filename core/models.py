"""
Модели для системы расчёта и прогнозирования среднего балла аттестата.

Структура:
    Student  — ученик
    Subject  — предмет
    Grade    — оценка за четверть (реальная или предсказанная)
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Student(models.Model):
    """Ученик. Хранит только имя; оценки связаны через Grade."""

    name: models.CharField = models.CharField(
        max_length=200,
        verbose_name="Имя ученика",
    )

    class Meta:
        verbose_name = "Ученик"
        verbose_name_plural = "Ученики"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Subject(models.Model):
    """
    Учебный предмет.

    max_grades_per_term — среднее ожидаемое количество оценок за четверть.
    Используется в алгоритме прогнозирования для оценки реалистичности
    набора рекомендуемых оценок.
    """

    name: models.CharField = models.CharField(
        max_length=200,
        verbose_name="Название предмета",
    )
    max_grades_per_term: models.PositiveIntegerField = models.PositiveIntegerField(
        verbose_name="Среднее кол-во оценок за четверть",
        default=10,
    )

    class Meta:
        verbose_name = "Предмет"
        verbose_name_plural = "Предметы"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Grade(models.Model):
    """
    Оценка ученика за конкретную четверть по конкретному предмету.

    value       — среднее значение за четверть (float, 2.0–5.0)
    is_predicted — True, если оценка является прогнозом, а не реальной
    """

    TERM_CHOICES: list[tuple[int, str]] = [
        (1, "1 четверть"),
        (2, "2 четверть"),
        (3, "3 четверть"),
        (4, "4 четверть"),
    ]

    student: models.ForeignKey = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="grades",
        verbose_name="Ученик",
    )
    subject: models.ForeignKey = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="grades",
        verbose_name="Предмет",
    )
    term: models.IntegerField = models.IntegerField(
        choices=TERM_CHOICES,
        verbose_name="Четверть",
    )
    value: models.FloatField = models.FloatField(
        validators=[MinValueValidator(2.0), MaxValueValidator(5.0)],
        verbose_name="Средняя оценка за четверть",
    )
    is_predicted: models.BooleanField = models.BooleanField(
        default=False,
        verbose_name="Прогноз",
    )

    class Meta:
        verbose_name = "Оценка"
        verbose_name_plural = "Оценки"
        # Один ученик — один предмет — одна четверть
        unique_together = [("student", "subject", "term")]
        ordering = ["subject__name", "term"]

    def __str__(self) -> str:
        flag = " [прогноз]" if self.is_predicted else ""
        return (
            f"{self.student.name} / {self.subject.name} / "
            f"Q{self.term}: {self.value:.2f}{flag}"
        )
