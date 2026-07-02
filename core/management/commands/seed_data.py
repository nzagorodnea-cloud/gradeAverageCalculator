"""
Management-команда для загрузки начальных данных.

Загружает:
    - Все предметы с max_grades_per_term
    - Дефолтного ученика
    - Оценки за 1, 2, 3 четверти
    - Прогнозируемые оценки за 4 четверть (лучшее из предыдущих)

Идемпотентна: повторный запуск не создаёт дублей.
"""

from typing import Optional
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Student, Subject, Grade


# ---------------------------------------------------------------------------
# Начальные данные
# ---------------------------------------------------------------------------

# Предметы: (название, среднее кол-во оценок за четверть)
SUBJECTS_DATA: list[tuple[str, int]] = [
    ('Биология', 10),
    ('География', 12),
    ('Иностранный язык', 14),
    ('Информатика', 8),
    ('История', 10),
    ('Литература', 17),
    ('Математика', 18),
    ('Обществознание', 7),
    ('Обзр', 7),
    ('Практикум по геометрии', 5),
    ('Русский язык', 18),
    ('Русский и литература', 7),
    ('Труд', 4),
    ('Физика', 15),
    ('Физическая культура', 30),
    ('Химия', 9),
]

# Оценки за 1 и 2 четверти: {название предмета: [оценка_1, оценка_2]}
GRADES_1_2: dict[str, list[Optional[float]]] = {
    'Биология':               [4.0, 4.0],
    'География':              [5.0, 5.0],
    'Иностранный язык':       [3.0, 4.0],
    'Информатика':            [3.0, 4.0],
    'История':                [3.0, 4.0],
    'Литература':             [4.0, 3.0],
    'Математика':             [3.0, 3.0],
    'Обществознание':         [3.0, 4.0],
    'Обзр':                   [5.0, 5.0],
    'Практикум по геометрии': [4.0, 3.0],
    'Русский язык':           [3.0, 3.0],
    'Русский и литература':   [3.0, 3.0],
    'Труд':                   [4.0, 5.0],
    'Физика':                 [4.0, 4.0],
    'Физическая культура':    [5.0, 5.0],
    'Химия':                  [4.0, 4.0],
}

# Оценки за 3 четверть: {название предмета: оценка_3}
GRADES_3: dict[str, Optional[float]] = {
    'Биология':               3.78,
    'География':              4.59,
    'Иностранный язык':       4.17,
    'Информатика':            3.60,
    'История':                4.00,
    'Литература':             4.00,
    'Математика':             3.37,
    'Обществознание':         3.43,
    'Обзр':                   5.00,
    'Практикум по геометрии': 4.05,
    'Русский язык':           3.43,
    'Русский и литература':   4.78,
    'Труд':                   5.00,
    'Физика':                 4.32,
    'Физическая культура':    5.00,
    'Химия':                  3.46,
}


def resolve_null_grade(
    value: Optional[float],
    prev_value: Optional[float],
    fallback: float = 3.0,
) -> float:
    """
    Обрабатывает null-значение оценки согласно правилу ТЗ:
        1. Если value не None → вернуть value.
        2. Если есть предыдущая оценка → вернуть её.
        3. Иначе → вернуть fallback (3.0).

    Args:
        value: Текущее значение оценки (может быть None).
        prev_value: Оценка за предыдущую четверть (может быть None).
        fallback: Значение по умолчанию при полном отсутствии данных.

    Returns:
        Гарантированно float.
    """
    if value is not None:
        return float(value)
    if prev_value is not None:
        return float(prev_value)
    return float(fallback)


class Command(BaseCommand):
    """
    Команда seed_data: загружает предметы, ученика и начальные оценки.

    Идемпотентна — безопасно запускать повторно.
    """

    help = 'Загружает начальные данные: предметы, ученика и оценки за 1–3 четверти'

    def handle(self, *args: object, **options: object) -> None:
        """Точка входа команды."""
        with transaction.atomic():
            self._seed_subjects()
            student = self._seed_student()
            self._seed_grades(student)

        self.stdout.write(self.style.SUCCESS(
            '✅ Начальные данные успешно загружены!'
        ))

    def _seed_subjects(self) -> None:
        """Создаёт предметы, если они ещё не существуют."""
        created_count = 0
        for name, max_grades in SUBJECTS_DATA:
            _, created = Subject.objects.get_or_create(
                name=name,
                defaults={'max_grades_per_term': max_grades},
            )
            if created:
                created_count += 1

        self.stdout.write(f'  Предметов создано: {created_count} / {len(SUBJECTS_DATA)}')

    def _seed_student(self) -> Student:
        """Создаёт дефолтного ученика, если он не существует."""
        student, created = Student.objects.get_or_create(name='Default Student')
        if created:
            self.stdout.write('  Создан Default Student')
        else:
            self.stdout.write('  Default Student уже существует')
        return student

    def _seed_grades(self, student: Student) -> None:
        """
        Создаёт оценки за 1, 2, 3 четверти и прогноз за 4 четверть.

        Для каждого предмета:
            - Загружает оценки за 1–2 четверти (из GRADES_1_2)
            - Загружает оценку за 3 четверть (из GRADES_3)
            - null-оценки обрабатываются через resolve_null_grade
            - 4 четверть: прогноз = лучшая из 1–3 четвертей (is_predicted=True)
        """
        subjects: dict[str, Subject] = {
            s.name: s for s in Subject.objects.all()
        }
        grade_count = 0

        for subject_name, subject in subjects.items():
            grades_12 = GRADES_1_2.get(subject_name, [None, None])
            grade_3_raw = GRADES_3.get(subject_name, None)

            # Оценка за 1 четверть
            g1: float = resolve_null_grade(
                grades_12[0] if len(grades_12) > 0 else None,
                None,
            )
            # Оценка за 2 четверть
            g2: float = resolve_null_grade(
                grades_12[1] if len(grades_12) > 1 else None,
                g1,
            )
            # Оценка за 3 четверть
            g3: float = resolve_null_grade(grade_3_raw, g2)

            # 4 четверть = лучшая из предыдущих (прогноз)
            g4: float = max(g1, g2, g3)

            term_data: list[tuple[int, float, bool]] = [
                (1, g1, False),
                (2, g2, False),
                (3, g3, False),
                (4, g4, True),
            ]

            for term, value, is_predicted in term_data:
                _, created = Grade.objects.get_or_create(
                    student=student,
                    subject=subject,
                    term=term,
                    defaults={
                        'value': value,
                        'is_predicted': is_predicted,
                    },
                )
                if created:
                    grade_count += 1

        self.stdout.write(f'  Оценок создано: {grade_count}')
