from datetime import date, datetime

import pytest

from habital.metrics import DAY, local_day, status, streaks, week_summary


@pytest.mark.parametrize(
    "end,offsets,expected",
    [
        ("2024-03-01", [1, 2], (2, 2)),
        ("2024-03-01", [2, 1, 0, 0], (3, 3)),
        ("2024-03-01", [4, 3, 2], (0, 3)),
        ("2024-03-01", [4, 3, 2, 0], (1, 3)),
        ("2025-01-01", [2, 1, 0, -1], (3, 3)),
        ("2024-09-09", [2, 1, 0], (3, 3)),
        ("2024-04-07", [2, 1, 0], (3, 3)),
        ("2024-03-01", [], (0, 0)),
    ],
)
def test_sequences(end, offsets, expected):
    today = date.fromisoformat(end)
    assert streaks([today - n * DAY for n in offsets], today) == expected


@pytest.mark.parametrize(
    "instant,day",
    [
        ("2024-01-01T02:59:59Z", "2023-12-31"),
        ("2024-01-01T03:00:00Z", "2024-01-01"),
        ("2024-09-08T03:59:59Z", "2024-09-07"),
        ("2024-09-08T04:00:00Z", "2024-09-08"),
        ("2024-04-07T03:01:00Z", "2024-04-06"),
        ("2024-04-07T04:01:00Z", "2024-04-07"),
    ],
)
def test_santiago(instant, day):
    assert local_day(datetime.fromisoformat(instant)) == date.fromisoformat(day)


def test_opportunities():
    today = date(2024, 3, 1)
    h = {
        "created_at": datetime(2024, 2, 27),
        "known_from": today - 2 * DAY,
        "days": {today - 2 * DAY},
        "pauses": [(today - DAY, today)],
    }
    assert [status(h, today + i * DAY, today) for i in range(-4, 2)] == [
        "No aplica",
        "Sin datos",
        "Completado",
        "No aplica",
        "Pendiente",
        "Futuro",
    ]
    week = week_summary([h], today)
    assert week[0]["day"].weekday() == 0
    assert week[1]["unknown"]
    assert [d["total"] for d in week] == [0, 0, 1, 0, 1, 0, 0]
