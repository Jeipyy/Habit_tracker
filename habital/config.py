import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"


def isolate():
    # En Windows las claves de entorno son insensibles a mayúsculas.
    for name in list(os.environ):
        if name.upper().startswith(("PG", "DATABASE_", "FLASK_", "SECRET_KEY")):
            del os.environ[name]
    os.environ["FLASK_SKIP_DOTENV"] = "1"
    os.environ["PGPASSFILE"] = str(ROOT / ".local" / "unused")


isolate()
