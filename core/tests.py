from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .management.commands.seed_data import SUBJECTS_DATA
from .models import Grade, Student, Subject
from .services import (
    _fill_missing_terms,
    _grades_to_reach_final,
    build_forecast,
    build_subject_rows,
    compute_overall_avg,
    get_current_term,
    round_grade,
)


class GradeServiceTests(TestCase):
    def test_round_grade_uses_half_up_rule(self):
        cases = [
            (2.49, 2),
            (2.50, 3),
            (3.49, 3),
            (3.50, 4),
            (4.50, 5),
        ]

        for raw_value, expected in cases:
            with self.subTest(raw_value=raw_value):
                self.assertEqual(round_grade(raw_value), expected)

    def test_compute_overall_avg_rounds_to_two_digits(self):
        self.assertEqual(compute_overall_avg([]), 0.0)
        self.assertEqual(compute_overall_avg([3, 4, 5]), 4.0)
        self.assertEqual(compute_overall_avg([4, 4, 5]), 4.33)

    def test_get_current_term_for_school_year_months(self):
        checks = [
            (9, 1),
            (12, 2),
            (2, 3),
            (7, 4),
        ]

        for month, expected in checks:
            with self.subTest(month=month):
                with patch("core.services.datetime") as fake_datetime:
                    fake_datetime.date.today.return_value.month = month
                    self.assertEqual(get_current_term(), expected)

    def test_fill_missing_terms_uses_best_previous_or_three(self):
        self.assertEqual(
            _fill_missing_terms({2: 4.0, 4: 5.0}),
            {1: 3.0, 2: 4.0, 3: 4.0, 4: 5.0},
        )

    def test_grades_to_reach_final_prefers_four_when_enough(self):
        achievable, recommended, new_avg = _grades_to_reach_final(
            fixed_terms=[5.0, 5.0, 5.0],
            current_term_value=2.0,
            target_final=5,
        )

        self.assertTrue(achievable)
        self.assertEqual(recommended, [4])
        self.assertEqual(new_avg, 3.0)

    def test_grades_to_reach_final_reports_impossible_target(self):
        achievable, recommended, new_avg = _grades_to_reach_final(
            fixed_terms=[2.0, 2.0, 2.0],
            current_term_value=2.0,
            target_final=5,
        )

        self.assertFalse(achievable)
        self.assertEqual(recommended, [])
        self.assertEqual(new_avg, 2.0)


class SubjectRowTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(name="Nikita")
        self.math = Subject.objects.create(name="Math", max_grades_per_term=10)
        self.history = Subject.objects.create(name="History", max_grades_per_term=8)

    def test_build_subject_rows_returns_all_subjects_with_grade_map(self):
        Grade.objects.create(
            student=self.student,
            subject=self.math,
            term=1,
            value=4.0,
        )
        Grade.objects.create(
            student=self.student,
            subject=self.math,
            term=2,
            value=5.0,
            is_predicted=True,
        )

        rows = build_subject_rows(self.student)

        self.assertEqual([row.subject.name for row in rows], ["History", "Math"])
        math_row = rows[1]
        self.assertEqual(math_row.annual_avg, 4.5)
        self.assertEqual(math_row.final_grade, 5)
        self.assertIsNone(math_row.grades[3])
        self.assertTrue(math_row.grades[2].is_predicted)


class ForecastTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(name="Nikita")
        self.math = Subject.objects.create(name="Math", max_grades_per_term=10)
        self.russian = Subject.objects.create(name="Russian", max_grades_per_term=10)

    def test_forecast_marks_too_high_goal_as_not_achievable(self):
        for subject in (self.math, self.russian):
            for term in range(1, 4):
                Grade.objects.create(
                    student=self.student,
                    subject=subject,
                    term=term,
                    value=2.0,
                )

        with patch("core.services.get_current_term", return_value=4):
            forecast = build_forecast(self.student, 5.0)

        self.assertFalse(forecast.is_achievable)
        self.assertEqual(forecast.max_possible_avg, 3.0)
        self.assertEqual(forecast.predictions, [])

    def test_forecast_builds_recommendations_for_reachable_goal(self):
        for term in range(1, 4):
            Grade.objects.create(
                student=self.student,
                subject=self.math,
                term=term,
                value=5.0,
            )
        Grade.objects.create(
            student=self.student,
            subject=self.math,
            term=4,
            value=2.0,
        )

        for term in range(1, 5):
            Grade.objects.create(
                student=self.student,
                subject=self.russian,
                term=term,
                value=4.0,
            )

        with patch("core.services.get_current_term", return_value=4):
            forecast = build_forecast(self.student, 4.5)

        self.assertTrue(forecast.is_achievable)
        self.assertEqual(forecast.result_avg, 4.5)
        self.assertEqual(len(forecast.predictions), 2)
        self.assertEqual(
            sum(bool(item.recommended) for item in forecast.predictions),
            1,
        )
        self.assertIn(
            [4],
            [item.recommended for item in forecast.predictions],
        )


class ViewTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(name="Nikita")
        self.subject = Subject.objects.create(name="Math", max_grades_per_term=10)

    def test_student_list_creates_student_from_post(self):
        response = self.client.post(reverse("student_list"), {"name": "New Student"})

        self.assertRedirects(response, reverse("student_list"))
        self.assertTrue(Student.objects.filter(name="New Student").exists())

    def test_student_delete_removes_student(self):
        response = self.client.post(
            reverse("student_delete", kwargs={"pk": self.student.pk})
        )

        self.assertRedirects(response, reverse("student_list"))
        self.assertFalse(Student.objects.filter(pk=self.student.pk).exists())

    def test_student_detail_renders_existing_grade_as_number_value(self):
        Grade.objects.create(
            student=self.student,
            subject=self.subject,
            term=1,
            value=4.5,
        )

        response = self.client.get(
            reverse("student_detail", kwargs={"pk": self.student.pk})
        )

        self.assertContains(response, 'value="4.50"')
        self.assertContains(response, 'data-original-value="4.50"')

    def test_grade_update_creates_grade_and_returns_recalculated_values(self):
        response = self.client.post(
            reverse("grade_update", kwargs={"pk": self.student.pk}),
            {
                "subject_id": self.subject.pk,
                "term": 1,
                "value": "4,5",
                "is_predicted": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        grade = Grade.objects.get(student=self.student, subject=self.subject, term=1)
        self.assertTrue(payload["success"])
        self.assertEqual(grade.value, 4.5)
        self.assertTrue(grade.is_predicted)
        self.assertEqual(payload["subject_final"], 5)
        self.assertEqual(payload["overall_avg"], 5.0)

    def test_grade_update_rejects_bad_term_and_value(self):
        bad_term = self.client.post(
            reverse("grade_update", kwargs={"pk": self.student.pk}),
            {
                "subject_id": self.subject.pk,
                "term": 5,
                "value": "4",
            },
        )
        bad_value = self.client.post(
            reverse("grade_update", kwargs={"pk": self.student.pk}),
            {
                "subject_id": self.subject.pk,
                "term": 1,
                "value": "6",
            },
        )

        self.assertEqual(bad_term.status_code, 400)
        self.assertEqual(bad_value.status_code, 400)
        self.assertEqual(Grade.objects.count(), 0)

    def test_save_grades_clamps_values_and_deletes_empty_cells(self):
        Grade.objects.create(
            student=self.student,
            subject=self.subject,
            term=2,
            value=4.0,
        )

        response = self.client.post(
            reverse("student_detail", kwargs={"pk": self.student.pk}),
            {
                "action": "save_grades",
                f"grade_{self.subject.pk}_1": "9",
                f"predicted_{self.subject.pk}_1": "1",
                f"grade_{self.subject.pk}_2": "",
            },
        )

        self.assertRedirects(
            response,
            reverse("student_detail", kwargs={"pk": self.student.pk}),
        )
        saved_grade = Grade.objects.get(
            student=self.student,
            subject=self.subject,
            term=1,
        )
        self.assertEqual(saved_grade.value, 5.0)
        self.assertTrue(saved_grade.is_predicted)
        self.assertFalse(
            Grade.objects.filter(
                student=self.student,
                subject=self.subject,
                term=2,
            ).exists()
        )


class SwaggerTests(TestCase):
    def test_swagger_ui_is_available(self):
        response = self.client.get(reverse("swagger_ui"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SwaggerUIBundle")
        self.assertContains(response, "/swagger.json")

    def test_swagger_json_contains_grade_endpoint(self):
        response = self.client.get(reverse("swagger_json"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["openapi"], "3.0.3")
        self.assertIn("/students/{id}/grade/", payload["paths"])
        self.assertIn("GradeUpdateResponse", payload["components"]["schemas"])


class SeedDataCommandTests(TestCase):
    def test_seed_data_is_idempotent(self):
        out = StringIO()

        call_command("seed_data", stdout=out)
        first_counts = (
            Subject.objects.count(),
            Student.objects.count(),
            Grade.objects.count(),
        )
        call_command("seed_data", stdout=out)
        second_counts = (
            Subject.objects.count(),
            Student.objects.count(),
            Grade.objects.count(),
        )

        self.assertEqual(first_counts, second_counts)
        self.assertEqual(Subject.objects.count(), len(SUBJECTS_DATA))
        self.assertTrue(Student.objects.filter(name="Default Student").exists())
