FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY manage.py .
COPY bustravel_project/ bustravel_project/
COPY booking/ booking/
COPY templates/ templates/
COPY static/ static/

RUN python manage.py collectstatic --noinput && \
    python manage.py migrate --noinput && \
    python manage.py seed_bustravel && \
    chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 5000

CMD ["gunicorn", "--workers", "2", "--worker-tmp-dir", "/dev/shm", "--bind", "0.0.0.0:5000", "--access-logfile", "-", "--error-logfile", "-", "bustravel_project.wsgi:application"]
