"""
Бизнес-логика: расчёт итогового балла и алгоритм прогнозирования.

Все функции являются чистыми (pure) — не изменяют БД напрямую,
а возвращают структуры данных, которые views интерпретирует дальше.

Содержит:
    get_current_term()      — текущая четверть по дате
    round_grade()           — округление по правилу аттестата
    compute_overall_avg()   — средний балл аттестата
    build_subject_rows()    — таблица предметов для ученика
    build_forecast()        — полный алгоритм прогнозирования
"""

from __future__ import annotations

import datetime
import math
from dataclasses import dataclass, field
from typing import Optional

from .models import Grade, Student, Subject

# ---------------------------------------------------------------------------
# Вспомогательные типы данных
# ---------------------------------------------------------------------------


@dataclass
class SubjectRow:
    """
    Одна строка таблицы предметов для страницы ученика.

    Attributes:
        subject:      объект предмета
        grades:       словарь {term: Grade | None} для термов 1–4
        annual_avg:   среднее арифметическое за все имеющиеся четверти
        final_grade:  итоговая оценка (round_grade от annual_avg), или None
    """

    subject: Subject
    grades: dict[int, Optional[Grade]]
    annual_avg: Optional[float]
    final_grade: Optional[int]


@dataclass
class PredictionResult:
    """
    Рекомендации по одному предмету для достижения целевого среднего.

    Attributes:
        subject_name:  название предмета
        current_avg:   текущая средняя за текущую четверть (из БД или заполненная)
        recommended:   список рекомендуемых оценок (4 или 5), может быть пустым
        new_term_avg:  новая средняя за четверть после добавления рекомендаций
        new_final:     новая итоговая оценка предмета после рекомендаций
    """

    subject_name: str
    current_avg: float
    recommended: list[int]
    new_term_avg: float
    new_final: int


@dataclass
class ForecastOutput:
    """
    Полный вывод прогноза для ученика.

    Attributes:
        desired:           желаемый средний балл
        current_avg:       текущий средний (до изменений)
        max_possible_avg:  максимально достижимый средний (все будущие = 5)
        is_achievable:     достижима ли цель
        current_term:      номер текущей четверти (1–4)
        predictions:       список PredictionResult по каждому предмету
        result_avg:        итоговый средний после применения всех рекомендаций
    """

    desired: float
    current_avg: float
    max_possible_avg: float
    is_achievable: bool
    current_term: int
    predictions: list[PredictionResult] = field(default_factory=list)
    result_avg: float = 0.0


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------


def get_current_term() -> int:
    """
    Определить текущую учебную четверть по системному месяцу.

    Маппинг:
        1  — сентябрь (9), октябрь (10)
        2  — ноябрь (11), декабрь (12)
        3  — январь (1), февраль (2), март (3)
        4  — апрель (4) … август (8)

    Returns:
        Целое число 1–4.
    """
    month: int = datetime.date.today().month
    if month in (9, 10):
        return 1
    if month in (11, 12):
        return 2
    if month in (1, 2, 3):
        return 3
    return 4  # апрель–август (4-я четверть или каникулы)


def round_grade(value: float) -> int:
    """
    Округление оценки по правилу аттестата:
        дробная часть >= 0.5  → вверх  (3.5 → 4)
        дробная часть <  0.5  → вниз   (3.49 → 3)

    Args:
        value: среднее значение оценки.

    Returns:
        Целое число (итоговая оценка).
    """
    floor_val: int = math.floor(value)
    frac: float = value - floor_val
    return floor_val + 1 if frac >= 0.5 else floor_val


def compute_overall_avg(final_grades: list[int]) -> float:
    """
    Итоговый средний балл аттестата = сумма итоговых / кол-во предметов.

    Args:
        final_grades: список итоговых оценок по предметам.

    Returns:
        Средний балл, округлённый до 2 знаков. 0.0 если список пуст.
    """
    if not final_grades:
        return 0.0
    return round(sum(final_grades) / len(final_grades), 2)


def _fill_missing_terms(known: dict[int, float]) -> dict[int, float]:
    """
    Заполнить пропущенные четверти (1–4) по правилу ТЗ:
        Нет оценки за четверть t →
            1. Лучшая из предыдущих четвертей (1..t-1).
            2. Если нет предыдущих → 3.0.

    Args:
        known: словарь {term: value} с известными числовыми значениями.

    Returns:
        Полный словарь {1: v, 2: v, 3: v, 4: v}.
    """
    result: dict[int, float] = {}
    for t in range(1, 5):
        if t in known:
            result[t] = known[t]
        else:
            prev: list[float] = [result[pt] for pt in range(1, t) if pt in result]
            result[t] = max(prev) if prev else 3.0
    return result


def _recalc_term_avg(base_value: float, added: list[int]) -> float:
    """
    Пересчитать среднее четверти с учётом добавленных оценок.

    Модель: base_value — это уже существующее среднее (как 1 агрегированная оценка).
    Добавляем к ней список новых оценок и вычисляем общее среднее.

    Args:
        base_value: текущее среднее за четверть.
        added:      список добавляемых оценок (например [4, 5, 4]).

    Returns:
        Новое среднее четверти.
    """
    if not added:
        return base_value
    total: float = base_value + sum(added)
    count: int = 1 + len(added)
    return total / count


# ---------------------------------------------------------------------------
# Построение таблицы предметов
# ---------------------------------------------------------------------------


def build_subject_rows(student: Student) -> list[SubjectRow]:
    """
    Сформировать список строк таблицы оценок для страницы ученика.

    Алгоритм:
    1. Загружаем все предметы и все оценки ученика (2 запроса к БД).
    2. Для каждого предмета собираем Grade|None по термам 1–4.
    3. Вычисляем annual_avg по имеющимся оценкам и final_grade.

    Args:
        student: объект ученика.

    Returns:
        Список SubjectRow, отсортированный по имени предмета.
    """
    subjects: list[Subject] = list(Subject.objects.order_by("name"))

    # Один запрос на все оценки ученика
    all_grades: dict[tuple[int, int], Grade] = {
        (g.subject_id, g.term): g
        for g in Grade.objects.filter(student=student).select_related("subject")
    }

    rows: list[SubjectRow] = []
    for subj in subjects:
        grades_by_term: dict[int, Optional[Grade]] = {
            t: all_grades.get((subj.id, t)) for t in range(1, 5)
        }
        # Числовые значения для расчёта (только непустые)
        term_values: dict[int, float] = {
            t: g.value for t, g in grades_by_term.items() if g is not None
        }
        avg: Optional[float] = (
            sum(term_values.values()) / len(term_values) if term_values else None
        )
        final: Optional[int] = round_grade(avg) if avg is not None else None

        rows.append(
            SubjectRow(
                subject=subj,
                grades=grades_by_term,
                annual_avg=avg,
                final_grade=final,
            )
        )
    return rows


# ---------------------------------------------------------------------------
# Алгоритм прогнозирования
# ---------------------------------------------------------------------------


def _grades_to_reach_final(
    fixed_terms: list[float],
    current_term_value: float,
    target_final: int,
    num_terms: int = 4,
) -> tuple[bool, list[int], float]:
    """
    Рассчитать минимальный набор оценок для текущей четверти,
    чтобы итоговая оценка по предмету стала >= target_final.

    Стратегия (приоритет по ТЗ):
        1. Сначала пробуем добавить «4» — минимизируем «5».
        2. Если «4» недостаточно за один шаг — добавляем «5».
        3. Цикл продолжается до достижения цели или лимита итераций.

    Args:
        fixed_terms:         значения зафиксированных четвертей (все кроме текущей).
        current_term_value:  текущая средняя за активную четверть.
        target_final:        желаемая итоговая оценка по предмету (2–5).
        num_terms:           количество четвертей (4).

    Returns:
        Кортеж (achievable, grades_list, new_term_avg):
            achievable    — True если цель достижима.
            grades_list   — список рекомендуемых оценок.
            new_term_avg  — новое среднее текущей четверти.
    """
    sum_fixed: float = sum(fixed_terms)

    # Проверяем достижимость: даже с текущей четвертью = 5
    best_possible_avg: float = (sum_fixed + 5.0) / num_terms
    if round_grade(best_possible_avg) < target_final:
        return False, [], current_term_value

    # Проверяем, нужны ли вообще изменения
    current_overall: float = (sum_fixed + current_term_value) / num_terms
    if round_grade(current_overall) >= target_final:
        return True, [], current_term_value

    # Итеративно добавляем оценки: сначала 4, затем 5
    added: list[int] = []
    running_sum: float = current_term_value  # виртуальная «1 оценка»
    running_count: int = 1

    for _ in range(60):  # защита от бесконечного цикла
        # Пробуем «4»
        for grade_candidate in (4, 5):
            new_sum: float = running_sum + grade_candidate
            new_count: int = running_count + 1
            new_term_avg: float = new_sum / new_count
            new_overall: float = (sum_fixed + new_term_avg) / num_terms
            if round_grade(new_overall) >= target_final:
                added.append(grade_candidate)
                return True, added, new_term_avg

        # Если за один шаг ни 4 ни 5 не помогли — добавляем 5 и идём дальше
        running_sum += 5
        running_count += 1
        added.append(5)
        new_term_avg = running_sum / running_count
        new_overall = (sum_fixed + new_term_avg) / num_terms
        if round_grade(new_overall) >= target_final:
            return True, added, new_term_avg

    # Не удалось достичь цели
    return False, added, running_sum / running_count


def build_forecast(student: Student, desired_avg: float) -> ForecastOutput:
    """
    Полный алгоритм прогноза для ученика.

    Шаги:
    1. Определить текущую четверть.
    2. Для каждого предмета заполнить пропущенные четверти (_fill_missing_terms).
    3. Вычислить current_avg и max_possible_avg.
    4. Если desired > max → ForecastOutput(is_achievable=False).
    5. Жадный алгоритм: итеративно поднимаем предмет с наименьшим «усилием»
       (минимум оценок для +1 к итоговой) пока не наберём нужную сумму.
    6. Сформировать PredictionResult для каждого предмета.

    Args:
        student:     объект ученика.
        desired_avg: желаемый средний балл (2.0–5.0).

    Returns:
        ForecastOutput с полными данными.
    """
    current_term: int = get_current_term()
    subjects: list[Subject] = list(Subject.objects.order_by("name"))

    # Один запрос — все оценки ученика
    all_grades: dict[tuple[int, int], Grade] = {
        (g.subject_id, g.term): g
        for g in Grade.objects.filter(student=student).select_related("subject")
    }

    # ── Подготовка данных ─────────────────────────────────────────────────
    # Для каждого предмета вычисляем filled, base_final, fixed_terms, current_q_value
    subject_filled: list[dict[int, float]] = []
    subject_base_final: list[int] = []
    subject_fixed_terms: list[list[float]] = []
    subject_cur_q: list[float] = []

    for subj in subjects:
        known: dict[int, float] = {
            t: all_grades[(subj.id, t)].value
            for t in range(1, 5)
            if (subj.id, t) in all_grades
        }
        filled: dict[int, float] = _fill_missing_terms(known)

        avg_all: float = sum(filled.values()) / 4
        base_final: int = round_grade(avg_all)

        # Текущая четверть: из БД (точнее) или из filled
        cur_g = all_grades.get((subj.id, current_term))
        cur_q_value: float = cur_g.value if cur_g else filled[current_term]

        # Фиксированные четверти (все кроме текущей)
        fixed: list[float] = [filled[t] for t in range(1, 5) if t != current_term]

        subject_filled.append(filled)
        subject_base_final.append(base_final)
        subject_fixed_terms.append(fixed)
        subject_cur_q.append(cur_q_value)

    # ── Текущий средний ───────────────────────────────────────────────────
    current_overall: float = compute_overall_avg(subject_base_final)

    # ── Максимально достижимый (все четверти >= current_term → 5) ─────────
    max_finals: list[int] = []
    for i, subj in enumerate(subjects):
        max_filled: dict[int, float] = {
            t: (5.0 if t >= current_term else subject_filled[i][t]) for t in range(1, 5)
        }
        max_avg: float = sum(max_filled.values()) / 4
        max_finals.append(round_grade(max_avg))
    max_overall: float = compute_overall_avg(max_finals)

    # ── Проверка достижимости ─────────────────────────────────────────────
    if desired_avg > max_overall:
        return ForecastOutput(
            desired=desired_avg,
            current_avg=current_overall,
            max_possible_avg=max_overall,
            is_achievable=False,
            current_term=current_term,
        )

    # ── Жадный алгоритм рекомендаций ─────────────────────────────────────
    n: int = len(subjects)
    achieved_finals: list[int] = list(subject_base_final)
    added_grades_per_subj: list[list[int]] = [[] for _ in range(n)]
    running_cur_q: list[float] = list(
        subject_cur_q
    )  # обновляется при добавлении оценок

    desired_sum: float = desired_avg * n
    current_sum: float = float(sum(achieved_finals))

    for _iteration in range(300):  # жёсткий лимит итераций
        if current_sum >= desired_sum - 0.49:
            break  # цель достигнута

        best_idx: int = -1
        best_cost: int = 9999
        best_new_grades: list[int] = []
        best_new_q_avg: float = 0.0

        for i in range(n):
            target_final: int = achieved_finals[i] + 1
            if target_final > 5:
                continue  # уже максимум по этому предмету

            achievable, new_grades, new_q_avg = _grades_to_reach_final(
                fixed_terms=subject_fixed_terms[i],
                current_term_value=running_cur_q[i],
                target_final=target_final,
                num_terms=4,
            )
            if not achievable:
                continue

            cost: int = len(new_grades)
            if cost < best_cost or (cost == best_cost and best_idx == -1):
                best_cost = cost
                best_idx = i
                best_new_grades = new_grades
                best_new_q_avg = new_q_avg

        if best_idx == -1:
            break  # некого поднимать

        # Применяем лучший вариант
        added_grades_per_subj[best_idx].extend(best_new_grades)
        running_cur_q[best_idx] = best_new_q_avg
        achieved_finals[best_idx] += 1
        current_sum += 1.0

    result_avg: float = compute_overall_avg(achieved_finals)

    # ── Формирование PredictionResult ─────────────────────────────────────
    predictions: list[PredictionResult] = []
    for i, subj in enumerate(subjects):
        recs: list[int] = added_grades_per_subj[i]

        # Новое среднее текущей четверти
        new_q_avg: float = _recalc_term_avg(subject_cur_q[i], recs)

        # Новая итоговая оценка предмета
        new_filled: dict[int, float] = dict(subject_filled[i])
        new_filled[current_term] = new_q_avg
        new_avg_all: float = sum(new_filled.values()) / 4
        new_final: int = round_grade(new_avg_all)

        predictions.append(
            PredictionResult(
                subject_name=subj.name,
                current_avg=subject_cur_q[i],
                recommended=recs,
                new_term_avg=round(new_q_avg, 2),
                new_final=new_final,
            )
        )

    return ForecastOutput(
        desired=desired_avg,
        current_avg=current_overall,
        max_possible_avg=max_overall,
        is_achievable=True,
        current_term=current_term,
        predictions=predictions,
        result_avg=result_avg,
    )
