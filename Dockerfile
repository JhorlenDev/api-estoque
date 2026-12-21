FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.production_settings

WORKDIR /app

RUN addgroup --system sigest \
    && adduser --system --ingroup sigest sigest

COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install -r /tmp/requirements.txt

COPY --chown=sigest:sigest . /app
RUN mkdir -p /app/staticfiles /app/.private-photos \
    && chown -R sigest:sigest /app/staticfiles /app/.private-photos

USER sigest

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-", "--error-logfile", "-"]
