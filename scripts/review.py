"""Revisión visual local, sin perfil personal ni acceso a otros orígenes."""

import logging
import sys
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from .demo import (
    HOST,
    create_app,
    free_port,
    instance,
    local_day,
    make_server,
    migrate,
    seed,
)

OUT = Path(sys.argv[1]).resolve()
if OUT.is_relative_to(Path(__file__).resolve().parents[1]):
    raise ValueError("Elige una carpeta fuera del repositorio")
OUT.mkdir(exist_ok=True, parents=True)


def record(page, url):
    """Captura únicamente el viewport con contenido sintético ya autenticado."""
    import subprocess

    import imageio_ffmpeg

    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(url)
    with subprocess.Popen(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-loglevel",
            "error",
            "-y",
            "-f",
            "image2pipe",
            "-framerate",
            "10",
            "-i",
            "-",
            "-an",
            "-vcodec",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(OUT / "Habital.mp4"),
        ],
        stdin=subprocess.PIPE,
    ) as encoder:

        def frames(n, scroll=0):
            for _ in range(n):
                if scroll:
                    page.evaluate("dy=>scrollBy(0,dy)", scroll)
                encoder.stdin.write(page.screenshot(type="jpeg", quality=93))

        frames(32)
        page.locator("#h2 button").click()
        page.locator("#h2").get_by_text("Deshacer").wait_for()
        frames(30)
        frames(24, 9)
        frames(18)
        frames(24, -10)
        page.get_by_text("Pendientes", exact=True).click()
        frames(26)
        page.get_by_text("Historial", exact=True).click()
        frames(36)
        page.get_by_label("Mes anterior").click()
        frames(32)
        page.click("text=Ajustes")
        frames(18)
        page.select_option("#theme", "light")
        frames(20)
        page.select_option("#theme", "dark")
        page.goto(url)
        frames(30)
        encoder.stdin.close()
    assert encoder.returncode == 0
    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(url + "/history")


def review(browser, url):
    errors = []
    ctx = browser.new_context(color_scheme="dark", service_workers="block")

    def only_local(route):
        if route.request.url.startswith(url + "/"):
            route.continue_()
        else:
            errors.append("Solicitud externa bloqueada")
            route.abort()

    ctx.route("**/*", only_local)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
    page.set_default_timeout(5000)

    def capture(name):
        page.wait_for_timeout(300)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name
        page.screenshot(path=OUT / (name + ".png"), full_page=False)

    page.set_viewport_size({"width": 1366, "height": 768})
    page.goto(url)
    capture("Acceso")
    page.locator("form[action='/demo'] button").click()
    for w, h in [(1366, 768), (390, 844), (360, 800), (768, 1024), (1920, 1080)]:
        page.set_viewport_size({"width": w, "height": h})
        capture(f"Hoy-{w}")
        if w <= 390:
            page.evaluate("scrollTo(0,document.body.scrollHeight)")
            assert page.locator("article").last.evaluate(
                "el=>el.getBoundingClientRect().bottom <= document.querySelector('nav').getBoundingClientRect().top"
            )
            page.evaluate("scrollTo(0,0)")
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_text("Historial", exact=True).click()
    capture("Historial-movil")
    page.set_viewport_size({"width": 1366, "height": 768})
    capture("Historial")
    if "--video" in sys.argv:
        record(page, url)
    page.get_by_label("Mes anterior").click()
    page.get_by_label("Mes siguiente").click()
    page.get_by_text("Ajustes", exact=True).click()
    page.select_option("#theme", "light")
    page.click("text=Guardar cambios")
    page.reload()
    assert page.locator("html").get_attribute("data-theme") == "light"
    page.goto(url)
    capture("Claro")
    page.emulate_media(reduced_motion="reduce")
    assert (
        page.evaluate("getComputedStyle(document.querySelector('button')).transitionDuration")
        == "0s"
    )
    page.click("text=Nuevo hábito")
    page.fill("#name", "Diseñar mañana")
    page.fill("#description", "Revisar pendientes")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    row = page.locator("article").filter(has_text="Diseñar mañana")
    row.locator("button").click()
    row.get_by_text("Deshacer").wait_for()
    assert row.locator("button").evaluate("el=>el===document.activeElement")
    page.reload()
    row.get_by_text("Deshacer").click()
    row.get_by_text("Marcar como hecho").wait_for()
    row.locator(".edit").click()
    page.fill("#name", "Diseñar la semana")
    page.click("text=Guardar cambios")
    row = page.locator("article").filter(has_text="Diseñar la semana")
    row.locator(".edit").click()
    page.click("text=Archivar hábito")
    page.click("text=Archivados")
    row.get_by_text("Restaurar").click()
    row.wait_for(state="detached")
    page.click("text=Todos")
    row.locator(".edit").click()
    page.click("summary")
    page.click("text=Sí, eliminar")
    page.click("text=Ajustes")
    page.click("text=Cerrar sesión")
    page.click("text=Crear una cuenta")
    page.fill("#username", "Ensayo")
    page.fill("#email", "ensayo@example.invalid")
    import secrets

    password = secrets.token_hex(12)
    page.fill("#password", password)
    page.click("button.primary")
    page.fill("#username", "Ensayo")
    page.fill("#password", password)
    page.click("button.primary")
    page.get_by_text("Todavía no tienes hábitos").wait_for()
    ctx.close()
    assert not errors, errors
    print(
        "OK: 5 tamaños, temas, teclado, movimiento, sesión y hábitos. Sin errores ni solicitudes externas de página."
    )


if __name__ == "__main__":
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    with instance() as cluster, sync_playwright() as pw:
        db = cluster.database("test")
        migrate(db, local_day())
        app = create_app(db, demo_id=seed(db))
        with make_server(HOST, free_port(), app, threaded=True) as server:
            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                browser = pw.chromium.launch(
                    channel="msedge",
                    args=[
                        "--disable-background-networking",
                        "--disable-sync",
                        "--disable-component-update",
                        "--disable-default-apps",
                        "--no-pings",
                        "--disable-quic",
                        "--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE 127.0.0.1",
                    ],
                )
                review(browser, f"http://{HOST}:{server.server_port}")
                browser.close()
            finally:
                server.shutdown()
                worker.join()
