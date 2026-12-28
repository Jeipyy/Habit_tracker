import re

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from psycopg2.errors import UniqueViolation
from werkzeug.security import check_password_hash, generate_password_hash

from .db import transaction

bp = Blueprint("auth", __name__)
login = LoginManager()
login.login_view = "auth.signin"
login.login_message = None


class Member(UserMixin):
    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]
        self.theme = row["theme"]


@login.user_loader
def load(uid):
    with transaction() as cur:
        cur.execute("SELECT id,username,theme FROM members WHERE id=%s", (uid,))
        row = cur.fetchone()
        return Member(row) if row else None


def start(member):
    session.clear()
    login_user(member)
    return redirect(url_for("habits.home"))


@bp.post("/demo")
def demo():
    uid = current_app.config["DEMO_ID"]
    if not uid:
        abort(404)
    return start(load(uid))


@bp.route("/login", methods=["GET", "POST"])
def signin():
    errors = {}
    if request.method == "POST":
        name = request.form.get("username", "")
        password = request.form.get("password", "")
        with transaction() as cur:
            cur.execute("SELECT * FROM members WHERE username=%s", (name,))
            row = cur.fetchone()
        try:
            valid = row and check_password_hash(row["password_hash"], password)
        except ValueError:
            valid = False
        if valid:
            return start(Member(row))
        errors["password"] = "Revisa tu usuario y contraseña."
    return render_template("account.html", errors=errors, register=False)


@bp.route("/register", methods=["GET", "POST"])
def register():
    errors = {}
    if request.method == "POST":
        name = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not 1 <= len(name) <= 100:
            errors["username"] = "Escribe un usuario de hasta 100 caracteres."
        if len(email) > 150 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            errors["email"] = "Ingresa un correo válido de hasta 150 caracteres."
        if len(password.strip()) < 8 or len(password) > 128:
            errors["password"] = "Usa entre 8 y 128 caracteres."
        if not errors:
            try:
                with transaction() as cur:
                    cur.execute(
                        """INSERT INTO members(username,email,password_hash)
                                   VALUES (%s,%s,%s)""",
                        (name, email, generate_password_hash(password)),
                    )
                flash("Cuenta creada. Ya puedes iniciar sesión.")
                return redirect(url_for("auth.signin"))
            except UniqueViolation:
                errors["username"] = "Ya existe ese usuario o correo. Prueba con otro."
    return render_template("account.html", errors=errors, register=True)


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for("auth.signin"))


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        theme = request.form.get("theme")
        if theme not in ("light", "dark", "system"):
            abort(400)
        with transaction() as cur:
            cur.execute("UPDATE members SET theme=%s WHERE id=%s", (theme, current_user.id))
        flash("Preferencia guardada.")
        return redirect(url_for("auth.settings"))
    return render_template("settings.html")
