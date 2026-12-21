"""Production settings for the containerized SIGEST API.

This module deliberately requires all deployment credentials from the
environment. It never falls back to the local SQLite database or a bundled
secret key.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F403,F401


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"{name} must be set in production")
    return value


def _csv(name, *, required=False):
    raw = os.environ.get(name, "")
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    if required and not values:
        raise ImproperlyConfigured(f"{name} must contain at least one value")
    return values


# Deployment identity and host policy.
SECRET_KEY = _required("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = list(_csv("ALLOWED_HOSTS", required=True))

# PostgreSQL is the only production database. No SQLite fallback is allowed.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _required("POSTGRES_DB"),
        "USER": _required("POSTGRES_USER"),
        "PASSWORD": _required("POSTGRES_PASSWORD"),
        "HOST": _required("DB_HOST"),
        "PORT": _required("DB_PORT"),
        "CONN_MAX_AGE": int(os.environ.get("DB_CONN_MAX_AGE", "60")),
        "OPTIONS": {"connect_timeout": 5},
    }
}

# Static files are collected into the image filesystem at startup.
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405

# Photographs remain private and durable through the named Docker volume.
PHOTOS_PRIVATE_ROOT = os.environ.get(
    "PHOTOS_PRIVATE_ROOT",
    str(Path(BASE_DIR) / ".private-photos"),  # noqa: F405
)

# The reverse proxy terminates TLS and forwards this header to Django.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"

CSRF_TRUSTED_ORIGINS = list(
    _csv("CSRF_TRUSTED_ORIGINS")
    or ("https://api.sigest.tefe.am.gov.br",)
)
CORS_ALLOWED_ORIGINS = _csv("CORS_ALLOWED_ORIGINS")

# Keep the production backend free of Django's console-only mailer. SMTP
# values are optional until a module actually sends email.
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    }
}

DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1 * 1024 * 1024

# Replace the development CORS policy with an explicit allowlist.
MIDDLEWARE = [
    middleware
    for middleware in MIDDLEWARE  # noqa: F405
    if middleware != "config.cors.DevCorsMiddleware"
]
MIDDLEWARE.insert(0, "config.cors.ProductionCorsMiddleware")
