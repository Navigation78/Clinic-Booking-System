FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Collect static files at build time. These values are only for this step.
RUN SECRET_KEY=build-only DATABASE_URL=sqlite:///build.db python manage.py collectstatic --noinput

CMD ["sh", "entrypoint.sh"]