import calendar
from datetime import date

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from psycopg2.errors import UniqueViolation

from .db import snapshot, transaction
from .metrics import DAY, status, week_summary

bp = Blueprint("habits", __name__)
FILTERS = {"all": "Todos", "todo": "Pendientes", "done": "Completados", "archive": "Archivados"}


def filters():
    view = request.args.get("view", "all")
    return {"view": view if view in FILTERS else "all", "q": request.args.get("q", "")[:100]}


@bp.get("/")
@login_required
def home():
    today = g.today
    habits = list(snapshot(today).values())
    active = [h for h in habits if not h["archived"]]
    done = sum(today in h["days"] for h in active)
    options = filters()
    view = options["view"]
    visible = [
        h
        for h in habits
        if h["archived"] == (view == "archive")
        and options["q"].casefold() in h["name"].casefold()
        and (view not in ("done", "todo") or (today in h["days"]) == (view == "done"))
    ]
    return render_template(
        "index.html",
        habits=visible,
        count=len(habits),
        total=len(active),
        done=done,
        percent=round(done * 100 / len(active)) if active else 0,
        week=week_summary(habits, today),
        filters=FILTERS,
        **options,
    )


def owned(cur, key):
    cur.execute(
        "SELECT * FROM routines WHERE id=%s AND user_id=%s FOR UPDATE", (key, current_user.id)
    )
    return cur.fetchone() or abort(404)


@bp.route("/new", methods=["GET", "POST"])
@bp.route("/<int:key>/edit", methods=["GET", "POST"])
@login_required
def edit(key=None):
    error = None
    habit = {}
    try:
        with transaction() as cur:
            if key is not None:
                habit = owned(cur, key)
                cur.execute("SELECT 1 FROM pauses WHERE habit_id=%s AND resumed IS NULL", (key,))
                habit["archived"] = bool(cur.fetchone())
            if request.method == "POST":
                name = request.form.get("name", "").strip()
                description = request.form.get("description", "").strip()
                if not name or len(name) > 100:
                    error = "Escribe un nombre de 1 a 100 caracteres."
                elif len(description) > 500 and description != habit.get("description"):
                    error = "La descripción admite hasta 500 caracteres."
                elif key is None:
                    cur.execute(
                        """INSERT INTO routines(user_id,name,description,created_at,known_from)
                                   VALUES (%s,%s,%s,%s,%s)""",
                        (current_user.id, name, description, g.today, g.today),
                    )
                else:
                    cur.execute(
                        """UPDATE routines SET name=%s,description=%s
                                   WHERE id=%s AND user_id=%s""",
                        (name, description, key, current_user.id),
                    )
                if not error:
                    flash("Hábito actualizado." if key is not None else "Hábito creado.")
                    return redirect(url_for("habits.home", **(filters() if key else {})))
    except UniqueViolation:
        error = "Ya tienes un hábito con ese nombre. Revisa también Archivados."
    return render_template("edit.html", habit=habit, error=error, **filters())


@bp.post("/<int:key>/<operation>")
@login_required
def change(key, operation):
    day = g.today
    with transaction() as cur:
        habit = owned(cur, key)
        cur.execute("SELECT 1 FROM pauses WHERE habit_id=%s AND resumed IS NULL", (key,))
        archived = bool(cur.fetchone())
        if operation in ("complete", "undo"):
            if archived or day < habit["known_from"] or request.form.get("day") != day.isoformat():
                abort(409)
            if operation == "complete":
                cur.execute(
                    """INSERT INTO completions(habit_id,day) VALUES (%s,%s)
                               ON CONFLICT (habit_id,day) DO NOTHING""",
                    (key, day),
                )
                flash("Hábito completado.")
            else:
                cur.execute("DELETE FROM completions WHERE habit_id=%s AND day=%s", (key, day))
                flash("Cumplimiento deshecho.")
        elif operation == "archive":
            if not archived:
                cur.execute(
                    """INSERT INTO pauses VALUES (%s,%s,NULL)
                               ON CONFLICT (habit_id,first_day) DO UPDATE SET resumed=NULL""",
                    (key, day),
                )
            flash("Hábito archivado. Conservamos su historial.")
        elif operation == "restore":
            cur.execute(
                "UPDATE pauses SET resumed=%s WHERE habit_id=%s AND resumed IS NULL", (day, key)
            )
            flash("Hábito restaurado.")
        elif operation == "delete":
            if request.form.get("confirm") != habit["name"]:
                abort(400)
            cur.execute("DELETE FROM routines WHERE id=%s AND user_id=%s", (key, current_user.id))
            flash("Hábito eliminado.")
        else:
            abort(404)
    return redirect(url_for("habits.home", **filters()))


@bp.get("/history")
@login_required
def history():
    habits = snapshot(g.today)
    selected = request.args.get("habit", type=int)
    if "habit" in request.args and selected not in habits:
        abort(404)
    habit = habits.get(selected) if selected else next(iter(habits.values()), None)
    try:
        day = date.fromisoformat(request.args.get("day", g.today.isoformat()))
        if day.year < 2 or day.year > 9998:
            abort(400)
    except ValueError:
        abort(400)
    month = day.replace(day=1)
    end = day.replace(day=calendar.monthrange(day.year, day.month)[1])
    states = (
        {month + DAY * i: status(habit, month + DAY * i, g.today) for i in range(end.day)}
        if habit
        else {}
    )
    return render_template(
        "history.html",
        habits=habits.values(),
        habit=habit,
        states=states,
        day=day,
        previous=month - DAY,
        following=end + DAY,
        offset=month.weekday(),
    )
