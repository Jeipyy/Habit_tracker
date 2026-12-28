import secrets

import psycopg2
from flask import Flask, abort, g, render_template, request
from flask_wtf import CSRFProtect
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from . import auth, habits, metrics
from .config import ROOT


def create_app(db, clock=metrics.local_day, demo_id=None):
    app = Flask(
        __name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static")
    )
    app.config.update(
        DB=db,
        SECRET_KEY=secrets.token_hex(32),
        DEMO_ID=demo_id,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_NAME="habital_demo" if demo_id else "habital_dev",
        MAX_CONTENT_LENGTH=32768,
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    auth.login.init_app(app)
    CSRFProtect(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(habits.bp)
    app.jinja_env.globals.update(months=metrics.MONTHS, weekdays=metrics.WEEK)

    @app.before_request
    def date_for_request():
        if request.method == "POST" and any("\x00" in v for v in request.form.values()):
            abort(400)
        g.today = clock()

    @app.after_request
    def protect(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.errorhandler(CSRFError)
    @app.errorhandler(HTTPException)
    @app.errorhandler(psycopg2.Error)
    def problem(error):
        code = error.code if isinstance(error, HTTPException) else 503
        message = "No pudimos completar la solicitud. Vuelve a intentarlo."
        if isinstance(error, CSRFError):
            message = "El formulario venció. Recarga la página e inténtalo otra vez."
        if code == 404:
            message = "No encontramos lo que buscas."
        if code == 409:
            message = "El hábito cambió. Recarga la página para ver su estado."
        return render_template("error.html", message=message, current_user=None), code

    return app
