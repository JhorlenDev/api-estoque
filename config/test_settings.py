"""Tests only: never uses the application database."""
from .settings import *  # noqa: F403
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:", "TEST": {"NAME": ":memory:"}}}
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
