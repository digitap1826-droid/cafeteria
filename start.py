"""Launch the local-only edition after installing requirements."""

import os, subprocess, sys
from pathlib import Path

os.chdir(Path(__file__).parent)
os.environ["LOCAL"] = "1"
os.environ.pop("DATABASE_URL", None)


def manage(*args):
    subprocess.run([sys.executable, "manage.py", *args], check=True)


manage("migrate")
manage(
    "shell",
    "-c",
    "from django.contrib.auth.models import User; from django.core.management import call_command; User.objects.filter(is_superuser=True).exists() or call_command('createsuperuser')",
)
print("Open http://127.0.0.1:8000/admin/ and add a table first.", flush=True)
manage("runserver", "127.0.0.1:8000", "--noreload")
