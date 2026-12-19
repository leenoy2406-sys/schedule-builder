"""Tests for checker.py. Run: python3 test_checker.py   (or: pytest)

The answer keys come from experiments/llm-only-scheduling/README.md.
"""
import os
from checker import load_test, check

HERE = os.path.dirname(os.path.abspath(__file__))


def T(n):
    return load_test(os.path.join(HERE, "tests", f"test{n}.json"))


def pick(course, part, *sessions):
    """pick('Statistics', 'Lecture', 'Wed 14:00-16:00') -> one pick in checker format."""
    out = []
    for s in sessions:
        day, times = s.split()
        start, end = times.split("-")
        out.append({"day": day, "start": start, "end": end})
    return {"course": course, "part": part, "sessions": out}


# ---------- README answer keys ----------

TEST1 = [  # the only valid schedule for test 1 (and the base of test 3)
    pick("Statistics", "Lecture", "Wed 14:00-16:00"),
    pick("Statistics", "Tutorial", "Thu 10:00-12:00"),
    pick("Simulation", "Lecture", "Tue 10:00-12:00"),
    pick("Simulation", "Tutorial", "Tue 12:00-14:00"),
    pick("Databases", "Lecture", "Thu 14:00-16:00"),
    pick("Databases", "Tutorial", "Tue 14:00-16:00"),
    pick("Human Factors", "Lecture", "Wed 12:00-14:00"),
    pick("Human Factors", "Tutorial", "Wed 10:00-12:00"),
    pick("Regression", "Lecture", "Thu 12:00-14:00"),
]


def test3_schedules():
    """Seven fixed classes; the Simulation tutorial and Regression lecture vary (README)."""
    fixed = [p for p in TEST1 if (p["course"], p["part"]) not in
             {("Simulation", "Tutorial"), ("Regression", "Lecture")}]
    combos = [("Thu 08:00-10:00", "Wed 08:00-10:00"), ("Thu 08:00-10:00", "Thu 12:00-14:00"),
              ("Thu 08:00-10:00", "Tue 12:00-14:00"), ("Tue 12:00-14:00", "Wed 08:00-10:00"),
              ("Tue 12:00-14:00", "Thu 12:00-14:00")]
    return [fixed + [pick("Simulation", "Tutorial", t), pick("Regression", "Lecture", r)]
            for t, r in combos]


TEST4 = [
    pick("Statistics", "Lecture", "Sun 9:00-11:00"),
    pick("Statistics", "Tutorial", "Sun 11:00-12:30"),
    pick("Databases", "Lecture", "Sun 12:30-14:00"),
    pick("Simulation", "Tutorial", "Tue 11:00-12:30"),
    pick("Databases", "Tutorial", "Tue 12:30-14:00"),
    pick("Regression", "Lecture", "Tue 14:00-16:00"),
    pick("Operations Research", "Lecture", "Tue 16:00-18:00"),
    pick("Economics", "Tutorial", "Tue 18:00-19:30"),
    pick("Operations Research", "Tutorial", "Wed 9:00-10:30"),
    pick("Human Factors", "Lecture", "Wed 10:30-12:30"),
    pick("Simulation", "Lecture", "Wed 12:30-14:30"),
    pick("Human Factors", "Tutorial", "Wed 14:30-16:00"),
    pick("Regression", "Tutorial", "Wed 16:00-17:30"),
    pick("Economics", "Lecture", "Wed 17:30-19:00"),
]

TEST5 = [
    pick("Simulation", "Lecture", "Sun 11:00-14:00"),
    pick("Statistics", "Tutorial", "Sun 14:00-15:30"),
    pick("Simulation", "Tutorial", "Sun 15:30-17:00"),
    pick("Databases", "Tutorial", "Tue 9:00-10:30"),
    pick("Human Factors", "Tutorial", "Tue 11:00-12:30"),
    pick("Statistics", "Lecture", "Tue 12:30-14:30"),
    pick("Regression", "Tutorial", "Tue 14:30-16:00"),
    pick("Human Factors", "Lecture", "Tue 16:30-18:30"),
    pick("Databases", "Lecture", "Wed 10:30-12:30"),
    pick("Regression", "Lecture", "Wed 12:30-14:30"),
    pick("Operations Research", "Lecture", "Wed 14:30-16:30"),
    pick("Operations Research", "Tutorial", "Wed 17:00-18:30"),
]


# ---------- the README answers must pass ----------

def test_readme_keys_pass():
    cases = {
        1: {"schedules": [TEST1], "claimed_count": 1},
        2: {"schedules": [], "claimed_count": 0},
        3: {"schedules": test3_schedules(), "claimed_count": 5},
        4: {"schedules": [TEST4], "claimed_days": 3, "claimed_waiting": 0},
        5: {"schedules": [TEST5], "claimed_days": 3, "claimed_waiting": 90},
    }
    for n, answer in cases.items():
        errors = check(T(n), answer)
        assert errors == [], f"test {n} should pass, got: {errors}"


# ---------- ChatGPT's test 5 answer must fail ----------

def test_chatgpt_test5_missing_class():
    # Reconstruction: the README gives the error, not ChatGPT's full table.
    # 11 classes (no Regression tutorial), called optimal with 2.5 hours of waiting.
    wrong = [p for p in TEST5 if (p["course"], p["part"]) != ("Regression", "Tutorial")]
    errors = check(T(5), {"schedules": [wrong], "claimed_days": 3, "claimed_waiting": 150})
    assert any(e.startswith("schedule 1: missing class: Regression Tutorial") for e in errors), errors


# ---------- every error type fires ----------

def has(errors, text):
    return any(text in e for e in errors)


def test_clash():
    # Move the Regression lecture onto the Statistics tutorial (Thu 10-12): same day, overlap.
    bad = [p for p in TEST1 if p["course"] != "Regression"] + [pick("Regression", "Lecture", "Thu 10:00-12:00")]
    assert has(check(T(1), {"schedules": [bad]}), "clash:")


def test_broken_constraint():
    # Statistics lecture on Sunday: a real group, but Sunday is a work day in test 1.
    bad = [p for p in TEST1 if (p["course"], p["part"]) != ("Statistics", "Lecture")]
    bad.append(pick("Statistics", "Lecture", "Sun 10:00-12:00"))
    assert has(check(T(1), {"schedules": [bad]}), "broken constraint:")


def test_group_not_in_list():
    bad = [p for p in TEST1 if p["course"] != "Regression"] + [pick("Regression", "Lecture", "Fri 10:00-12:00")]
    assert has(check(T(1), {"schedules": [bad]}), "group not in the list:")


def test_wrong_count():
    # Test 3 has 5 valid schedules; listing only 4 is wrong.
    assert has(check(T(3), {"schedules": test3_schedules()[:4], "claimed_count": 4}),
               "wrong count of valid schedules")
    # Test 2 has none; inventing one is wrong too.
    assert has(check(T(2), {"schedules": [TEST1]}), "wrong count of valid schedules")


def test_empty_answer():
    # An empty or unparsed answer must fail every test, also test 2 (no solution).
    for n in range(1, 6):
        assert has(check(T(n), {}), "no answer:"), f"test {n} accepted an empty answer"
    # Saying "no solution" explicitly is still correct for test 2.
    assert check(T(2), {"schedules": []}) == []


def test_wrong_optimum():
    # A valid but worse test 5 schedule: Regression tutorial on Thursday instead of Tuesday.
    worse = [p for p in TEST5 if (p["course"], p["part"]) != ("Regression", "Tutorial")]
    worse.append(pick("Regression", "Tutorial", "Thu 09:30-11:00"))  # adds a 4th day
    # The claims match this schedule (4 days, 180 minutes), so only the optimum is wrong.
    errors = check(T(5), {"schedules": [worse], "claimed_days": 4, "claimed_waiting": 180})
    assert errors and all(e.startswith("wrong optimum") for e in errors), errors


def test_duplicate_schedule():
    # All 5 schedules are there, but the first one is listed twice.
    sch = test3_schedules()
    errors = check(T(3), {"schedules": sch + [sch[0]], "claimed_count": 5})
    assert errors == ["duplicate schedule: 6 listed, only 5 different"], errors


def test_missing_claim():
    # Tests 4 and 5 ask for days and waiting time, so leaving them out is an error.
    for n, best in ((4, TEST4), (5, TEST5)):
        errors = check(T(n), {"schedules": [best]})
        assert len(errors) == 2 and all(e.startswith("missing claim:") for e in errors), errors


def test_time_formats():
    # A bare hour is fine: "14" means "14:00".
    short = [{**p, "sessions": [{**s, "start": s["start"].split(":")[0], "end": s["end"].split(":")[0]}
                                for s in p["sessions"]]} for p in TEST1]
    assert check(T(1), {"schedules": [short]}) == []
    # An unreadable time is reported as an error, not a crash.
    for bad_time in ("noon", "25:00"):
        bad = TEST1[:-1] + [{"course": "Regression", "part": "Lecture",
                             "sessions": [{"day": "Thu", "start": bad_time, "end": "14:00"}]}]
        assert has(check(T(1), {"schedules": [bad]}), "unreadable time:")


def test_wrong_claim():
    errors = check(T(5), {"schedules": [TEST5], "claimed_days": 3, "claimed_waiting": 60})
    assert errors == ["wrong claim: says 60 min waiting, its schedule has 90"], errors


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in globals().items() if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL  {name}\n      {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
