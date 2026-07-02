# Grade Project

[![Tests](https://github.com/nzagorodnea-cloud/gradeAverageCalculator/actions/workflows/tests.yml/badge.svg)](https://github.com/nzagorodnea-cloud/gradeAverageCalculator/actions/workflows/tests.yml)
[![Coverage Status](https://coveralls.io/repos/github/nzagorodnea-cloud/gradeAverageCalculator/badge.svg?branch=main)](https://coveralls.io/github/nzagorodnea-cloud/gradeAverageCalculator?branch=main)

Небольшой Django-проект для расчета среднего балла ученика и прогноза,
какие оценки нужно получить, чтобы выйти на нужный результат.

## Что умеет

- добавлять и удалять учеников;
- хранить оценки по предметам за 4 четверти;
- считать итоговую оценку по предмету;
- считать общий средний балл;
- подсказывать, какие 4 или 5 надо получить для цели;
- сохранять оценку без перезагрузки страницы через AJAX.

## Как запустить локально

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

После запуска открыть:

```text
http://127.0.0.1:8000/
```

## Как запустить в Docker

```bash
docker compose up --build
```

Приложение будет доступно на:

```text
http://127.0.0.1:8000/
```

## Тесты

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
python manage.py makemigrations --check --dry-run
python manage.py check
```

Тесты проверяют расчеты, прогноз, страницы, AJAX-сохранение оценок и
идемпотентность команды `seed_data`.

`pytest` также создает `coverage.xml`; GitHub Actions отправляет его в
Coveralls. Локально отправку можно запустить так:

```bash
coveralls
```
