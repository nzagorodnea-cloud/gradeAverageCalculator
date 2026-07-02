# Grade Project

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
python manage.py test
python manage.py makemigrations --check --dry-run
python manage.py check
```

Тесты проверяют расчеты, прогноз, страницы, AJAX-сохранение оценок и
идемпотентность команды `seed_data`.
