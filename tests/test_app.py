import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import pytest

from habital.factory import create_app
from habital.metrics import DAY
from habital.migrate import migrate

TODAY = date(2024, 3, 1)
PASSWORD = secrets.token_hex(16)


@pytest.fixture
def app(db):
    assert migrate(db, TODAY) == migrate(db, TODAY) == []
    clock = [TODAY]
    app = create_app(db, clock=lambda: clock[0])
    app.config.update(TESTING=True, CLOCK=clock)
    return app


def token(client):
    return re.search('name="csrf_token" value="([^"]+)"', client.get("/login").text)[1]


def post(client, path, **data):
    return client.post(path, data=dict(csrf_token=token(client), **data))


def account(app, name="José"):
    client = app.test_client()
    assert (
        post(
            client, "/register", username=name, password=PASSWORD, email=name + "@example.invalid"
        ).status_code
        == 302
    )
    assert post(client, "/login", username=name, password=PASSWORD).status_code == 302
    return client


def test_accounts(app):
    c = app.test_client()
    assert c.get("/").status_code == 302
    assert c.post("/register").status_code == c.post("/login").status_code == 400
    assert post(c, "/demo").status_code == 404
    assert "correo válido" in post(c, "/register", username=" ", email="mal", password="").text
    c = account(app)
    assert (
        "Ya existe"
        in post(
            c, "/register", username=" José ", email="u@example.invalid", password=PASSWORD
        ).text
    )
    assert "Todavía no" in c.get("/").text
    assert "Sin hábitos activos" in c.get("/").text
    assert c.get("/logout").status_code == 405
    for path in [
        "/logout",
        "/new",
        "/settings",
        "/1/complete",
        "/1/delete",
        "/1/archive",
        "/1/edit",
    ]:
        assert c.post(path).status_code == 400
    assert post(c, "/settings", theme="dark").status_code == 302
    assert 'data-theme="dark"' in c.get("/").text
    assert post(c, "/logout").status_code == 302
    assert c.get("/history").status_code == 302
    assert "Revisa" in post(c, "/login", username="josé", password=PASSWORD).text


def test_owner_and_validation(app):
    a, b = account(app), account(app, "Ana")
    for name in [" ", "x" * 101]:
        assert "1 a 100" in post(a, "/new", name=name).text
    assert "500 caracteres" in post(a, "/new", name="Leer", description="x" * 501).text
    assert post(a, "/new", name=" Ñandú ", description="<b>hola</b>").status_code == 302
    assert "Ya tienes" in post(a, "/new", name="Ñandú").text
    assert "&lt;b&gt;hola&lt;/b&gt;" in a.get("/").text
    assert "Ñandú" not in b.get("/").text + b.get("/history").text
    assert b.get("/history?habit=1").status_code == b.get("/1/edit").status_code == 404
    for action in ["edit", "complete", "undo", "archive", "restore", "delete"]:
        assert post(b, "/1/" + action, name="Otro", confirm="Ñandú", day=TODAY).status_code == 404
    assert post(b, "/new", name="Ñandú").status_code == 302
    assert post(a, "/1/edit", name="Correr", description="Parque").status_code == 302
    assert "Correr" in a.get("/?q=COR").text
    assert "Sin coincidencias" in a.get("/?q=leer").text
    assert post(a, "/1/delete").status_code == 400
    assert post(a, "/1/delete", confirm="Correr").status_code == 302
    assert "Todavía no" in a.get("/").text


def test_archive_and_progress(app):
    a = account(app)
    for name in ("Uno", "Dos", "Tres"):
        post(a, "/new", name=name)
    assert post(a, "/1/complete", day=TODAY + DAY).status_code == 409
    for key in (1, 2):
        post(a, f"/{key}/complete", day=TODAY)
    page = a.get("/").text
    assert "2 de 3" in page and "67%" in page
    assert "Tres" not in a.get("/?view=done").text
    post(a, "/1/archive")
    assert "1 de 2" in a.get("/").text
    assert "Uno" in a.get("/?view=archive").text
    assert post(a, "/1/complete", day=TODAY).status_code == 409
    post(a, "/1/restore")
    assert "2 de 3" in a.get("/").text
    post(a, "/1/archive")
    app.config["CLOCK"][0] += DAY * 2
    post(a, "/1/restore")
    assert "1 de marzo, Completado" in a.get("/history?habit=1").text
    assert "2 de marzo, No aplica" in a.get("/history?habit=1").text
    assert "3 de marzo, Pendiente" in a.get("/history?habit=1").text
    assert "racha de 0 días" in a.get("/").text


def test_concurrent_streak(app, db):
    one = account(app)
    two = app.test_client()
    post(two, "/login", username="José", password=PASSWORD)
    clock = app.config["CLOCK"]
    clock[0] -= 2 * DAY
    post(one, "/new", name="Leer")
    for _ in range(2):
        post(one, "/1/complete", day=clock[0])
        clock[0] += DAY
    assert "racha de 2 días" in one.get("/").text
    for action, count, run in [("complete", 1, 3), ("undo", 0, 2)]:
        barrier = Barrier(2)

        def send(client, barrier=barrier, action=action):
            csrf = token(client)
            barrier.wait(timeout=5)
            return client.post("/1/" + action, data={"csrf_token": csrf, "day": TODAY}).status_code

        with ThreadPoolExecutor(2) as pool:
            assert list(pool.map(send, (one, two))) == [302, 302]
        with db() as cur:
            cur.execute("SELECT count(*) AS n FROM completions WHERE day=%s", (TODAY,))
            assert cur.fetchone()["n"] == count
        assert f"racha de {run} días" in one.get("/").text


def test_recovery_after_write_error(app, db):
    client = account(app)
    post(client, "/new", name="Revisar")
    with db() as cur:
        cur.execute("ALTER TABLE completions ADD CONSTRAINT synthetic_failure CHECK(false)")
    result = post(client, "/1/complete", day=TODAY)
    assert result.status_code == 503
    assert "synthetic_failure" not in result.text
    assert "0 de 1" in client.get("/").text
    with db() as cur:
        cur.execute("ALTER TABLE completions DROP CONSTRAINT synthetic_failure")
    post(client, "/1/complete", day=TODAY)
    assert "1 de 1" in client.get("/").text


def test_long_list(app, db):
    c = account(app)
    with db() as cur:
        cur.execute(
            """INSERT INTO routines(user_id,name,known_from,created_at)
                       SELECT 1,'Acción '||n,%s,%s FROM generate_series(1,25) n""",
            (TODAY, TODAY),
        )
    assert "0 de 25" in c.get("/").text
    assert c.get("/?q=acción+12").text.count("<article") == 1
    assert post(c, "/12/complete?view=todo&q=Acción", day=TODAY).location.startswith(
        "/?view=todo&q="
    )
    assert "1 de 25" in c.get("/").text
