"""
Формы для системы расчёта среднего балла.
"""

from django import forms

from .models import Student


class StudentForm(forms.ModelForm):
    """Форма создания/редактирования ученика."""

    class Meta:
        model = Student
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Введите имя ученика",
                }
            )
        }
        labels = {
            "name": "Имя ученика",
        }


class GradeForm(forms.Form):
    """Форма ввода/редактирования оценки за четверть."""

    value = forms.FloatField(
        min_value=2.0,
        max_value=5.0,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm grade-input",
                "step": "0.01",
                "min": "2",
                "max": "5",
            }
        ),
        label="Оценка",
    )
    is_predicted = forms.BooleanField(required=False, label="Прогноз")


class ForecastForm(forms.Form):
    """Форма ввода желаемого среднего балла для прогноза."""

    desired_avg = forms.DecimalField(
        min_value=2.0,
        max_value=5.0,
        decimal_places=2,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "2.00",
                "max": "5.00",
                "placeholder": "Например: 4.50",
            }
        ),
        label="Желаемый средний балл",
    )
