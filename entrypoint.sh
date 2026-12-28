#!/bin/sh
set -e

python manage.py migrate --noinput
# TODO: add "python manage.py seed_clinic" here once the seed command exists

exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000}