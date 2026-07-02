#!/bin/bash
set -e

echo "==> Running migrations..."
python manage.py migrate --noinput

echo "==> Creating superuser..."
python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print('Superuser created.')
else:
    print('Superuser already exists.')
"

echo "==> Loading initial data..."
python manage.py seed_data

echo "==> Starting server..."
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2
