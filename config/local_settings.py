"""Local-only settings for testing the PostgreSQL container over HTTP.

This module is intentionally not used by the production compose file. It keeps
the production security defaults in ``config.production_settings`` intact while
allowing a developer to open Django Admin on a temporary local port.
"""

from .production_settings import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]

# Local HTTP only. Production remains HTTPS-only.
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
SECURE_HSTS_PRELOAD = False
CSRF_TRUSTED_ORIGINS = []
