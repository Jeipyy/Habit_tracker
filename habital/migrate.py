"""Conversión conservadora de las dos estructuras conocidas en una sola transacción."""

from habital.config import ROOT


def migrate(db, today):
    with db() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(748701)")
        cur.execute("""SELECT to_regclass('migration_version') AS version,
                       to_regclass('users') AS old, to_regclass('logs') AS logs""")
        state = cur.fetchone()
        if state["version"]:
            cur.execute("SELECT version, diagnostic FROM migration_version")
            row = cur.fetchone()
            if row["version"] != 1:
                raise ValueError("Versión desconocida")
            return row["diagnostic"]
        cur.execute((ROOT / "Database/schema.sql").read_text(encoding="utf8"))
        report = []
        if state["old"]:
            import_old(cur, today, bool(state["logs"]), report)
        cur.execute("INSERT INTO migration_version VALUES (1,%s)", (report,))
        return report


def import_old(cur, today, has_logs, report):
    cur.execute("""SELECT 1 FROM users GROUP BY username HAVING count(*)>1
                   UNION ALL SELECT 1 FROM users WHERE btrim(username)='' OR created_at IS NULL""")
    if cur.fetchone():
        raise ValueError("Identidad ambigua o incompleta. Resolver antes de importar.")
    cur.execute("""INSERT INTO members(id,username,email,password_hash,created_at)
                   SELECT id,username,email,password_hash,created_at FROM users""")
    cur.execute("""SELECT *, count(*) OVER (PARTITION BY user_id,name) AS copies
                   FROM habits ORDER BY id""")
    starts = {}
    for h in cur.fetchall():
        key = h["id"]
        if has_logs and (h["frequency_period"] != "daily" or h["goal_quantity"] != 1):
            report.append(f"Hábito {key}: frecuencia o meta requiere revisión")
            continue
        if (
            not h["user_id"]
            or not h["created_at"]
            or h["created_at"].date() > today
            or not h["name"].strip()
            or h["copies"] > 1
        ):
            report.append(f"Hábito {key}: propietario, fecha o nombre ambiguo")
            continue
        starts[key] = h["created_at"].date()
        cur.execute(
            """INSERT INTO routines(id,user_id,name,description,created_at,known_from,legacy_streak)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (
                key,
                h["user_id"],
                h["name"],
                h["description"],
                h["created_at"],
                today,
                h.get("streak"),
            ),
        )
    if has_logs:
        cur.execute("""SELECT *, count(*) OVER (PARTITION BY habit_id,completed_at) AS copies,
                       bool_and(is_completed IS TRUE) OVER (PARTITION BY habit_id,completed_at) AS agreed
                       FROM logs ORDER BY id""")
        for log in cur.fetchall():
            key, day = log["habit_id"], log["completed_at"]
            label = f"Registro {log['id']}: "
            if not day or key not in starts or not starts[key] <= day <= today:
                report.append(label + "fecha o hábito no aplicable")
            elif not log["agreed"]:
                report.append(label + "incompleto, ambiguo o contradictorio")
            else:
                cur.execute(
                    """INSERT INTO completions VALUES (%s,%s,NULL)
                               ON CONFLICT DO NOTHING""",
                    (key, day),
                )
                if not cur.rowcount:
                    report.append(label + "duplicado")
    cur.execute(
        """SELECT setval('members_id_seq', greatest(1,coalesce(max(id),0)+1), false) FROM users"""
    )
    cur.execute(
        """SELECT setval('routines_id_seq', greatest(1,coalesce(max(id),0)+1), false) FROM habits"""
    )
