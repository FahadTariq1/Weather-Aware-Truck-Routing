"""Single-process WSGI deployment keeps the forecast cache shared across threads."""
import os
import secrets
from pathlib import Path

from django.core.management import call_command


def initialize_secret(path):
    if not path.exists():
        with open(path, "x", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
            file.write(secrets.token_urlsafe(64))
    return path.read_text().strip()


if __name__ == "__main__":
    os.environ["DJANGO_SECRET_KEY"] = initialize_secret(Path("/data/django-secret"))
    from config.wsgi import application
    from waitress import serve

    call_command("migrate", interactive=False)
    serve(application, host="0.0.0.0", port=8000, threads=8, expose_tracebacks=False)
