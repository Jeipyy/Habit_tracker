import secrets
from datetime import date
from unittest.mock import patch

import pytest
from werkzeug.security import generate_password_hash

from habital.migrate import migrate
from scripts.local import Cluster

TODAY = date(2024, 3, 1)
LEGACY_PASSWORD = secrets.token_hex(16)
USERS = """CREATE TABLE users(id serial PRIMARY KEY,username varchar(100) NOT NULL,
           email varchar(150) UNIQUE NOT NULL,password_hash text NOT NULL,
           created_at timestamp DEFAULT current_timestamp)"""
HABITS = """CREATE TABLE habits(id serial PRIMARY KEY,user_id integer REFERENCES users ON DELETE CASCADE,
            name varchar(100) NOT NULL,description text,created_at timestamp DEFAULT current_timestamp,
            {})"""


def test_external_rejected_without_network():
    cluster = object.__new__(Cluster)
    cluster.names = {"habital_test"}
    cluster.port = 55123
    with patch("scripts.local.psycopg2.connect") as connect:
        for db, kwargs in [
            ("habital_test", {"host": "example.invalid"}),
            ("habital_test", {"port": 5432}),
            ("another", {}),
        ]:
            with pytest.raises(ValueError):
                cluster.connect(db, **kwargs)
        connect.assert_not_called()


def test_marker(db):
    with db() as cur:
        from psycopg2 import sql

        cur.execute("SELECT current_database() AS name")
        cur.execute(
            sql.SQL("COMMENT ON DATABASE {} IS 'incorrect'").format(
                sql.Identifier(cur.fetchone()["name"])
            )
        )
    with pytest.raises(RuntimeError, match="propiedad"):
        migrate(db, TODAY)


def legacy(db, console):
    password_hash = generate_password_hash(LEGACY_PASSWORD, method="pbkdf2:sha256")
    with db() as cur:
        cur.execute(USERS)
        cur.execute(
            "INSERT INTO users VALUES (9,'Sol','sol@example.invalid',%s,'2024-01-01')",
            (password_hash,),
        )
        if not console:
            cur.execute("ALTER TABLE users ADD UNIQUE(username)")
        cur.execute(
            HABITS.format(
                "goal_quantity integer DEFAULT 1,frequency_period varchar(50) DEFAULT 'daily'"
                if console
                else "streak integer DEFAULT 0"
            )
        )
        cur.execute("""INSERT INTO habits(id,user_id,name,description,created_at)
                       VALUES (15,9,'Leer','Poesía','2024-02-01')""")
        if console:
            cur.execute("""CREATE TABLE notes(id serial PRIMARY KEY,user_id integer REFERENCES users,
                           title varchar(200),content text NOT NULL,created_at timestamp DEFAULT now());
                           INSERT INTO notes(user_id,content) VALUES (9,'Prueba');
                           INSERT INTO habits(id,user_id,name,frequency_period) VALUES (18,9,'Museo','weekly');
                           CREATE TABLE logs(id serial PRIMARY KEY,habit_id integer REFERENCES habits,
                           completed_at date DEFAULT current_date,is_completed boolean DEFAULT true);
                           INSERT INTO logs(habit_id,completed_at,is_completed) VALUES
                           (15,'2024-02-29',true),(15,'2024-02-29',true),(15,'2024-02-28',false),
                           (15,'2024-02-28',true),(15,NULL,true),(15,'2024-03-02',true),
                           (15,'2024-01-30',true),(18,'2024-02-29',true)""")
        else:
            cur.execute("UPDATE habits SET streak=42")
    return password_hash


@pytest.mark.parametrize("console", [True, False])
def test_versions(db, console):
    hashed = legacy(db, console)
    report = migrate(db, TODAY)
    assert migrate(db, TODAY) == report
    with db() as cur:
        cur.execute("""SELECT m.password_hash,r.id,r.user_id,r.created_at::date,r.description,r.legacy_streak
                       FROM members m JOIN routines r ON r.user_id=m.id""")
        assert cur.fetchall() == [
            {
                "password_hash": hashed,
                "id": 15,
                "user_id": 9,
                "created_at": date(2024, 2, 1),
                "description": "Poesía",
                "legacy_streak": None if console else 42,
            }
        ]
        cur.execute("SELECT * FROM completions")
        assert cur.fetchall() == (
            [{"habit_id": 15, "day": date(2024, 2, 29), "recorded_at": None}] if console else []
        )
        if console:
            assert len(report) == 8
            cur.execute("SELECT content,(SELECT count(*) FROM logs) AS n FROM notes")
            assert cur.fetchone() == {"content": "Prueba", "n": 8}
        cur.execute("UPDATE routines SET name='Título'")
    migrate(db, TODAY)
    with db() as cur:
        cur.execute("SELECT name FROM routines")
        assert cur.fetchone()["name"] == "Título"


def test_rollback(db):
    legacy(db, True)
    with db() as cur:
        cur.execute("INSERT INTO users VALUES (10,'Sol','otro@example.invalid','x','2024-01-01')")
    with pytest.raises(ValueError, match="ambigua"):
        migrate(db, TODAY)
    with db() as cur:
        cur.execute("SELECT to_regclass('members') AS result")
        assert cur.fetchone()["result"] is None
        cur.execute("UPDATE users SET username='Otra' WHERE id=10")
    assert migrate(db, TODAY)


def test_signup_legacy_password(db):
    import re

    from habital.factory import create_app

    legacy(db, False)
    migrate(db, TODAY)
    c = create_app(db, clock=lambda: TODAY).test_client()
    csrf = re.search('name="csrf_token" value="([^"]+)"', c.get("/login").text)[1]
    assert (
        c.post(
            "/login", data={"username": "Sol", "password": LEGACY_PASSWORD, "csrf_token": csrf}
        ).status_code
        == 302
    )
    assert "Contador anterior sin verificar · 42" in c.get("/history").text
    assert "29 de febrero, Sin datos" in c.get("/history?day=2024-02-29").text
