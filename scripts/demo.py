"""Inicia Habital en primer plano. Ctrl+C cierra también PostgreSQL."""

import argparse
import secrets

from werkzeug.security import generate_password_hash
from werkzeug.serving import make_server

from habital.factory import create_app
from habital.metrics import DAY, local_day
from habital.migrate import migrate

from .local import HOST, free_port, instance

SAMPLES = [
    ("Leer 15 minutos", "Un capítulo antes de dormir", 8),
    ("Practicar Python", "Resolver un ejercicio corto", 4),
    ("Caminar", "Una vuelta por el barrio", 12),
    ("Preparar la mochila", "Cuadernos, botella y cargador", 0),
    ("Anotar gastos", "", 2),
    ("Regar las plantas", "Revisar la humedad de la tierra", 1),
]


def seed(db):
    today = local_day()
    with db() as cur:
        cur.execute("SELECT id FROM members WHERE username='Luna'")
        existing = cur.fetchone()
        if existing:
            return existing["id"]
        cur.execute(
            """INSERT INTO members(username,email,password_hash)
                       VALUES ('Luna','luna@example.invalid',%s) RETURNING id""",
            (generate_password_hash(secrets.token_hex(32)),),
        )
        uid = cur.fetchone()["id"]
        for i, (name, desc, run) in enumerate(SAMPLES):
            start = today - (41 - i) * DAY
            cur.execute(
                """INSERT INTO routines(user_id,name,description,created_at,known_from)
                           VALUES (%s,%s,%s,%s,%s) RETURNING id""",
                (uid, name, desc, start, start),
            )
            key = cur.fetchone()["id"]
            for n in range(42 - i):
                if (
                    (n == 0 and i in (0, 2, 4))
                    or 0 < n <= run
                    or (n > run + 1 and (n + i) % (3 + i) != 0)
                ):
                    cur.execute(
                        "INSERT INTO completions VALUES (%s,%s,%s)",
                        (key, today - n * DAY, today - n * DAY),
                    )
        return uid


def run(kind="demo", fresh=False, initialize=False):
    with instance() as cluster:
        db = cluster.database(kind, fresh=fresh)
        if initialize or (kind == "demo" and db.created):
            for line in migrate(db, local_day()):
                print(line)
        if initialize:
            print("Base de desarrollo lista.")
            return
        with db() as cur:
            cur.execute("SELECT to_regclass('migration_version') AS installed")
            if not cur.fetchone()["installed"]:
                raise RuntimeError("Primero ejecuta python -m scripts.demo --init-dev")
            cur.execute("SELECT version FROM migration_version")
            if cur.fetchone()["version"] != 1:
                raise RuntimeError("Versión de base incompatible")
        app = create_app(db, demo_id=seed(db) if kind == "demo" else None)
        port = free_port(5010)
        with make_server(HOST, port, app, threaded=True) as server:
            print(f"Habital · http://{HOST}:{port} · Ctrl+C para cerrar", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", action="store_true", help="Demo nueva sin borrar la anterior")
    parser.add_argument("--init-dev", action="store_true")
    args = parser.parse_args()
    run("dev" if args.init_dev else "demo", args.fresh and not args.init_dev, args.init_dev)
