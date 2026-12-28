from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("America/Santiago")
DAY = timedelta(days=1)
MONTHS = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
WEEK = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def local_day(instant=None):
    return (instant or datetime.now(ZONE)).astimezone(ZONE).date()


def streaks(days, today):
    last = None
    run = best = 0
    for day in sorted(set(days)):
        if day > today:
            break
        run = run + 1 if last and day - last == DAY else 1
        best = max(best, run)
        last = day
    return (run if last in (today, today - DAY) else 0), best


def status(habit, day, today):
    if day > today:
        return "Futuro"
    if day < habit["created_at"].date():
        return "No aplica"
    if day in habit["days"]:
        return "Completado"
    if day < habit["known_from"]:
        return "Sin datos"
    if any(start <= day and (end is None or day < end) for start, end in habit["pauses"]):
        return "No aplica"
    return "Pendiente" if day == today else "Omitido"


def week_summary(habits, today):
    monday = today - DAY * today.weekday()
    summary = []
    for i in range(7):
        day = monday + DAY * i
        states = [status(h, day, today) for h in habits]
        done = states.count("Completado")
        total = done + states.count("Omitido") + states.count("Pendiente")
        summary.append({"day": day, "done": done, "total": total, "unknown": "Sin datos" in states})
    return summary
