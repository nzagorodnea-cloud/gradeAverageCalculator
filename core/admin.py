"""Django Admin registration for core models."""

from django.contrib import admin

from .models import Grade, Student, Subject


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "max_grades_per_term")
    search_fields = ("name",)


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ("student", "subject", "term", "value", "is_predicted")
    list_filter = ("term", "is_predicted", "subject")
    search_fields = ("student__name", "subject__name")
