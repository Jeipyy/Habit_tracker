from flask import current_app
from flask_login import current_user

from .metrics import streaks


def transaction(*, snapshot=False):
    return current_app.config["DB"](snapshot=snapshot)


def snapshot(today):
    """Tres consultas para toda la cuenta, con una vista consistente del historial."""
    with transaction(snapshot=True) as cur:
        uid = current_user.id
        cur.execute("""SELECT * FROM routines WHERE user_id=%s ORDER BY id""", (uid,))
        habits = {h["id"]: dict(h, days=set(), pauses=[], archived=False) for h in cur}
        cur.execute(
            """SELECT habit_id,day FROM completions JOIN routines ON habit_id=id
                       WHERE user_id=%s AND day<=%s""",
            (uid, today),
        )
        for row in cur:
            if row["habit_id"] in habits:
                habits[row["habit_id"]]["days"].add(row["day"])
        cur.execute(
            """SELECT habit_id,first_day,resumed FROM pauses JOIN routines ON habit_id=id
                       WHERE user_id=%s""",
            (uid,),
        )
        for row in cur:
            h = habits.get(row["habit_id"])
            if h:
                h["pauses"].append((row["first_day"], row["resumed"]))
                if row["resumed"] is None:
                    h["archived"] = True
    for h in habits.values():
        h["streak"], h["best"] = streaks(h["days"], today)
    return habits
