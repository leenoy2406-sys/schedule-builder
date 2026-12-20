"""Tests for the link to the app's solver. Run: python test_solver.py"""
import json
from pathlib import Path

from clash import find_clashes
from solver import build_schedule

TWO = """Calculus 1
Lecture: Sun 10-12, Tue 10-12 (Cohen) | Mon 14-16 (Levi)
Tutorial: Wed 8-9 | Thu 12-13
Statistics
Lecture: Sun 11-13 | Mon 10-12"""


def sessions(schedule):
    return [s for c in schedule["classes"] for s in c["sessions"]]


def as_classes(schedule):
    out = []
    for text in sessions(schedule):
        day, hours = text.split()
        start, end = hours.split("-")
        out.append({"name": text, "day": day, "start": start, "end": end})
    return out


# A normal week: every part is chosen once, and the separate rule in clash.py agrees there is no clash.
r = build_schedule(TWO)
assert r["found"] and r["search_complete"] and not r["input_problems"]
assert r["combinations_found"] == 6  # 2 x 2 x 2 = 8, minus the 2 where Sun 10-12 meets Sun 11-13
assert len(r["schedules"]) == 5
for s in r["schedules"]:
    assert len(s["classes"]) == 3
    assert find_clashes(as_classes(s)) == []
scores = [s["match_score"] for s in r["schedules"]]
assert scores == sorted(scores, reverse=True)

# Fixed commitments, hours and free days are hard rules.
r = build_schedule(TWO, fixed="Work: Sun 9-17")
assert r["found"] and not any(t.startswith("Sun") for s in r["schedules"] for t in sessions(s))
r = build_schedule(TWO, earliest_start="9:00", free_days=["Sun"])
assert r["combinations_found"] == 1
assert sorted(sessions(r["schedules"][0])) == ["Mon 10:00-12:00", "Mon 14:00-16:00", "Thu 12:00-13:00"]

# A flexible free day is allowed, and counted. The setting must not leak into the next call.
one = "Calculus\nLecture: Sun 10-12"
assert not build_schedule(one, free_days=["Sun"])["found"]
assert build_schedule(one, free_days=["Sun"], free_days_flexible=True)["schedules"][0]["classes_on_wanted_free_days"] == 1
assert build_schedule(one)["schedules"][0]["classes_on_wanted_free_days"] == 0

# Lecturer preferences change the order.
lect = "Calculus\nLecture: Sun 10-12 (Cohen) | Mon 10-12 (Levi)"
for name in ("Cohen", "Levi"):
    assert build_schedule(lect, preferred_lecturers=[name])["schedules"][0]["classes"][0]["lecturer"] == name

# No solution: reasons and suggestions are plain text, even with special characters in a name.
r = build_schedule("A & B <x>\nLecture: Sun 10-12\nC\nLecture: Sun 11-13")
assert not r["found"] and r["schedules"] == []
assert "A & B <x>" in r["reasons"][0] and "Sunday 10:00-12:00" in r["reasons"][0]
assert r["suggestions"] and "Apply" not in "".join(r["suggestions"])

# Hebrew input.
r = build_schedule("חדו״א\nהרצאה: א 10-12 (כהן) | ב 14-16")
assert r["combinations_found"] == 2 and r["schedules"][0]["classes"][0]["course"] == "חדו״א"

# Text that cannot be read is reported, also when the rest works.
r = build_schedule(TWO + "\nLab: sometime", fixed="Gym: later")
assert r["found"] and len(r["input_problems"]) == 2
assert "Saturday" in build_schedule("A\nLecture: Sun 10-12, Sat 10-12")["input_problems"][0]

# Bad input is an error, never an empty schedule.
for bad in (dict(courses=""), dict(courses="nothing here"), dict(courses=one, earliest_start="25:00"),
            dict(courses=one, earliest_start="18:00", latest_end="9:00"), dict(courses=one, free_days=["Sat"])):
    try:
        build_schedule(**bad)
    except ValueError:
        continue
    raise AssertionError(f"accepted bad input: {bad}")


def solve_eval(number, **settings):
    """Run one of the eval tests through the solver, with few days and no gaps."""
    path = Path(__file__).resolve().parent.parent / "evals" / "tests" / f"test{number}.json"
    test = json.loads(path.read_text(encoding="utf-8"))
    rules, lines = test["constraints"], []
    for course in test["courses"]:
        lines.append(course["name"])
        for part, groups in course["parts"].items():
            lines.append(f"{part}: " + " | ".join(
                ", ".join(f"{s['day']} {s['start']}-{s['end']}" for s in group) for group in groups))
    # The tool has no finish time per day, so "leave by 13:00 on Thursday" is a commitment from 13:00.
    leave = "\n".join(f"Leave: {day} {end}-22:00" for day, end in rules["day_latest_end"].items())
    r = build_schedule("\n".join(lines), leave, earliest_start=rules["earliest_start"],
                       free_days=rules["days_off"], fewer_days=True, no_gaps=True, **settings)
    assert r["search_complete"] and not r["input_problems"]
    best = r["schedules"][0]
    assert find_clashes(as_classes(best)) == []
    return best["campus_days"], best["gap_hours"] * 60


# ignore_breaks: days on campus and waiting minutes of the best schedule.
assert solve_eval(4, ignore_breaks=True) == (3, 0)
assert solve_eval(5, ignore_breaks=True) == (3, 90)
# Off by default, and it must not leak from the calls above: the break penalty still decides test 4.
assert solve_eval(4) == solve_eval(4, ignore_breaks=False) == (3, 30)

print("All tests passed")
