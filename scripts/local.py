"""Una sola instancia controlada por el proceso que la inició."""

import json
import re
import secrets
import socket
import subprocess
from contextlib import closing, contextmanager
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from habital.config import HOST, ROOT, isolate

HOME = ROOT / ".local" / "habital-v1"
DATA = HOME / "cluster"
OWNER = HOME / "owner.json"
BIN = Path(r"C:\Program Files\PostgreSQL\18\bin")


def free_port(preferred=0):
    with socket.socket() as sock:
        try:
            sock.bind((HOST, preferred))
        except OSError:
            sock.bind((HOST, 0))
        return sock.getsockname()[1]


def pg(command, *args):
    subprocess.run([BIN / (command + ".exe"), *args], check=True, stdout=subprocess.DEVNULL)


def provision():
    if OWNER.exists():
        return json.loads(OWNER.read_text())
    HOME.mkdir(parents=True, exist_ok=False)
    password = secrets.token_hex(32)
    key = secrets.token_hex(12)
    pwfile = HOME / "init.pw"
    pwfile.write_text(password, encoding="ascii")
    try:
        pg(
            "initdb",
            "-D",
            DATA,
            "-U",
            "owner_" + key,
            "--auth=scram-sha-256",
            "--encoding=UTF8",
            "--locale=C",
            "--pwfile",
            pwfile,
        )
    finally:
        pwfile.unlink()
    owner = {"key": key, "password": password, "path": str(DATA.resolve())}
    OWNER.write_text(json.dumps(owner))
    return owner


class Cluster:
    def __init__(self, owner, port):
        self.owner = owner
        self.port = port
        self.role = "owner_" + owner["key"]
        self.pid = (DATA / "postmaster.pid").read_text().splitlines()[0]
        self.names = {"postgres"}
        self.identity = str(int.from_bytes((DATA / "global/pg_control").read_bytes()[:8], "little"))

    def connect(self, name, *, host=HOST, port=None):
        if host != HOST or port not in (None, self.port) or name not in self.names:
            raise ValueError("Destino no autorizado")
        lines = (DATA / "postmaster.pid").read_text().splitlines()
        if (
            lines[0] != self.pid
            or Path(lines[1]).resolve() != DATA.resolve()
            or int(lines[3]) != self.port
            or lines[5] != HOST
            or json.loads(OWNER.read_text()) != self.owner
        ):
            raise RuntimeError("Instancia no reconocida")
        conn = psycopg2.connect(
            host=HOST,
            hostaddr=HOST,
            port=self.port,
            dbname=name,
            user=self.role,
            password=self.owner["password"],
            connect_timeout=3,
            sslmode="disable",
            gssencmode="disable",
        )
        try:
            with conn.cursor() as cur:
                cur.execute("""SELECT current_database(), current_user, inet_server_addr()::text,
                               inet_server_port(), system_identifier::text,
                               current_setting('data_directory') FROM pg_control_system()""")
                db, user, ip, number, identity, path = cur.fetchone()
                if (db, user, ip, number, identity) != (
                    name,
                    self.role,
                    HOST + "/32",
                    self.port,
                    self.identity,
                ) or Path(path).resolve() != DATA.resolve():
                    raise RuntimeError("Identidad incorrecta")
            conn.commit()
            return conn
        except Exception:
            conn.close()
            raise

    def database(self, kind, fresh=False):
        if kind not in ("dev", "demo", "test"):
            raise ValueError("Base desconocida")
        suffix = secrets.token_hex(6) if kind == "test" or fresh else ""
        name = "habital_" + kind + suffix
        marker = self.owner["key"] + ":" + name
        with closing(self.connect("postgres")) as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (name,))
                created = not cur.fetchone()
                if created:
                    identifier = sql.Identifier(name)
                    cur.execute(sql.SQL("CREATE DATABASE {}").format(identifier))
                    cur.execute(
                        sql.SQL("COMMENT ON DATABASE {} IS %s").format(identifier), (marker,)
                    )
        self.names.add(name)

        @contextmanager
        def transaction(*, snapshot=False):
            with (
                closing(self.connect(name)) as conn,
                conn,
                conn.cursor(cursor_factory=RealDictCursor) as cur,
            ):
                if snapshot:
                    cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                cur.execute("""SELECT shobj_description(oid,'pg_database') AS marker
                               FROM pg_database WHERE datname=current_database()""")
                if cur.fetchone()["marker"] != marker:
                    raise RuntimeError("Falta la marca de propiedad")
                cur.execute("SET LOCAL TIME ZONE 'America/Santiago'")
                yield cur

        transaction.created = created
        return transaction


@contextmanager
def instance():
    isolate()
    owner = provision()
    if (
        not re.fullmatch("[0-9a-f]{24}", owner["key"])
        or owner["path"] != str(DATA.resolve())
        or DATA.resolve() != DATA
        or (DATA / "postmaster.pid").exists()
    ):
        raise RuntimeError("Revisa la instancia local. No se interrumpió ningún proceso.")
    port = free_port()
    pg(
        "pg_ctl",
        "start",
        "-w",
        "-D",
        DATA,
        "-l",
        HOME / "postgres.log",
        "-o",
        f"-h {HOST} -p {port} -c cluster_name=habital_{owner['key']}",
    )
    cluster = Cluster(owner, port)
    try:
        yield cluster
    finally:
        pid = DATA / "postmaster.pid"
        if pid.exists() and pid.read_text().splitlines()[0] == cluster.pid:
            pg("pg_ctl", "stop", "-w", "-D", DATA, "-m", "fast")
