"""
Кастомные шаблонные фильтры для приложения core.
"""

from typing import Any, Optional

from django import template

register = template.Library()


@register.filter
def get_item(dictionary: dict, key: Any) -> Optional[Any]:
    """
    Позволяет получить значение из словаря по ключу в шаблоне.

    Использование: {{ my_dict|get_item:key_var }}

    Args:
        dictionary: Словарь (или любой объект с методом .get).
        key: Ключ для поиска.

    Returns:
        Значение или None.
    """
    if hasattr(dictionary, "get"):
        return dictionary.get(key)
    return None


@register.filter
def mul(value: float, arg: float) -> float:
    """
    Умножает значение на аргумент.

    Использование: {{ value|mul:10 }}
    """
    try:
        return float(value) * float(arg)
    except (TypeError, ValueError):
        return 0.0


@register.filter
def sub(value: float, arg: float) -> float:
    """
    Вычитает аргумент из значения.

    Использование: {{ value|sub:2 }}
    """
    try:
        return float(value) - float(arg)
    except (TypeError, ValueError):
        return 0.0
