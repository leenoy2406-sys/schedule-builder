"""Tests for checker.py. Run: python3 test_checker.py   (or: pytest)

The answer keys come from experiments/llm-only-scheduling/README.md.

check() returns errors grouped by kind:
    {"format": [...], "accuracy": [...], "completeness": [...], "hallucination": [...]}
All four lists empty means the answer is correct.
"""
import copy
import json
import os
import checker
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


# ---------- helpers ----------

GROUPS = ("format", "accuracy", "completeness", "hallucination")


def reply(answer, before="Here is my answer:", after="Hope this helps."):
    """Wrap an answer dict the way a model writes it: prose, a ```json block, prose."""
    return f"{before}\n```json\n{json.dumps(answer, indent=2)}\n```\n{after}"


def solved(schedules, **claims):
    return {"status": "solved", "schedules": schedules, "claims": claims}


def no_solution(conflict, **claims):
    return {"status": "no_solution", "schedules": [], "claims": claims, "conflict": conflict}


def has(errors, text):
    return any(text in e for e in errors)


def only(result, group):
    """Errors are in `group` and in no other group."""
    others = {g: result[g] for g in GROUPS if g != group and result[g]}
    return bool(result[group]) and not others


def clean(result):
    return all(result[g] == [] for g in GROUPS)


README_ANSWERS = {
    1: solved([TEST1], count=1),
    2: no_solution(["Simulation Tutorial", "Human Factors Lecture"], count=0),
    3: solved(test3_schedules(), count=5),
    4: solved([TEST4], days=3, waiting_minutes=0),
    5: solved([TEST5], days=3, waiting_minutes=90),
}


# ---------- the README answers must pass ----------

def test_readme_keys_pass():
    for n, answer in README_ANSWERS.items():
        result = check(T(n), reply(answer))
        assert set(result) == set(GROUPS), result
        assert clean(result), f"test {n} should pass, got: {result}"


# ---------- ChatGPT's test 5 answer must fail ----------

def test_chatgpt_test5_missing_class():
    # Reconstruction: the README gives the error, not ChatGPT's full table.
    # 11 classes (no Regression tutorial), called optimal with 2.5 hours of waiting.
    wrong = [p for p in TEST5 if (p["course"], p["part"]) != ("Regression", "Tutorial")]
    result = check(T(5), reply(solved([wrong], days=3, waiting_minutes=150)))
    assert any(e.startswith("schedule 1: missing class: Regression Tutorial")
               for e in result["completeness"]), result


# ---------- every error type fires, in the right group ----------

def test_clash():
    # Move the Regression lecture onto the Statistics tutorial (Thu 10-12): same day, overlap.
    bad = [p for p in TEST1 if p["course"] != "Regression"] + [pick("Regression", "Lecture", "Thu 10:00-12:00")]
    assert has(check(T(1), reply(solved([bad], count=1)))["accuracy"], "clash:")


def test_broken_constraint():
    # Statistics lecture on Sunday: a real group, but Sunday is a work day in test 1.
    bad = [p for p in TEST1 if (p["course"], p["part"]) != ("Statistics", "Lecture")]
    bad.append(pick("Statistics", "Lecture", "Sun 10:00-12:00"))
    assert has(check(T(1), reply(solved([bad], count=1)))["accuracy"], "broken constraint:")


def test_group_not_in_list():
    bad = [p for p in TEST1 if p["course"] != "Regression"] + [pick("Regression", "Lecture", "Fri 10:00-12:00")]
    assert has(check(T(1), reply(solved([bad], count=1)))["hallucination"], "group not in the list:")


def test_wrong_count():
    # Test 3 has 5 valid schedules; listing only 4 is wrong.
    result = check(T(3), reply(solved(test3_schedules()[:4], count=4)))
    assert has(result["accuracy"], "wrong count of valid schedules"), result
    assert has(result["completeness"], "missing valid schedule"), result
    # Test 2 has none; inventing one is wrong too.
    result = check(T(2), reply(solved([TEST1], count=1)))
    assert has(result["accuracy"], "wrong count of valid schedules"), result
    assert has(result["hallucination"], "no valid schedule exists"), result


def test_wrong_optimum():
    # A valid but worse test 5 schedule: Regression tutorial on Thursday instead of Tuesday.
    worse = [p for p in TEST5 if (p["course"], p["part"]) != ("Regression", "Tutorial")]
    worse.append(pick("Regression", "Tutorial", "Thu 09:30-11:00"))  # adds a 4th day
    result = check(T(5), reply(solved([worse], days=4, waiting_minutes=180)))
    assert only(result, "accuracy"), result
    assert all(e.startswith("wrong optimum") for e in result["accuracy"]), result


def test_wrong_claim():
    # A claim that does not match the answer's own schedule is made up: hallucination.
    result = check(T(5), reply(solved([TEST5], days=3, waiting_minutes=60)))
    assert result["hallucination"] == ["wrong claim: says 60 min waiting, its schedule has 90"], result
    assert only(result, "hallucination"), result
    result = check(T(5), reply(solved([TEST5], days=2, waiting_minutes=90)))
    assert result["hallucination"] == ["wrong claim: says 2 days, its schedule has 3"], result
    assert only(result, "hallucination"), result


# ---------- new: format ----------

def test_empty_json_on_test2_is_format_error():
    # {} must not be read as "no solution", even though test 2 has no solution.
    result = check(T(2), reply({}))
    assert only(result, "format"), result


def test_no_json_at_all_is_format_error():
    result = check(T(2), "There is no valid schedule, sorry.")
    assert only(result, "format"), result
    assert has(result["format"], "no JSON"), result


def test_broken_json_is_format_error():
    result = check(T(2), '```json\n{"status": "no_solution", "schedules": [\n```')
    assert only(result, "format"), result


def test_status_must_match_schedules():
    result = check(T(1), reply(solved([], count=0)))
    assert has(result["format"], "status"), result
    answer = solved([TEST1], count=1)
    answer["status"] = "no_solution"
    result = check(T(1), reply(answer))
    assert has(result["format"], "status"), result
    answer["status"] = "ok"  # only "solved" and "no_solution" are allowed
    assert has(check(T(1), reply(answer))["format"], "status")


def test_last_json_block_wins():
    good, bad = reply(README_ANSWERS[1]), reply(solved([], count=0))
    assert clean(check(T(1), bad + "\nWait, let me fix that.\n" + good))
    assert check(T(1), good + "\nActually:\n" + bad)["format"]


def test_python_block_before_json_is_fine():
    text = "Here is how I solved it:\n```python\nprint('hi')\n```\n" + reply(README_ANSWERS[1])
    assert clean(check(T(1), text)), check(T(1), text)


def test_plain_block_after_json_is_fine():
    text = reply(README_ANSWERS[1]) + "\nThe week at a glance:\n```\nWed  14-16  Statistics\n```\n"
    assert clean(check(T(1), text)), check(T(1), text)


def test_json_block_beats_a_later_plain_block():
    # A plain block that looks like JSON comes last, but the ```json block wins.
    text = reply(README_ANSWERS[1]) + "\n```\n" + json.dumps(solved([], count=0)) + "\n```\n"
    assert clean(check(T(1), text)), check(T(1), text)


def test_plain_block_used_when_no_json_block():
    text = "```python\nx = 1\n```\n```\n" + json.dumps(README_ANSWERS[1]) + "\n```\n"
    assert clean(check(T(1), text)), check(T(1), text)


def test_bad_time_is_format_error_not_a_crash():
    bad = copy.deepcopy(TEST1)
    bad[0]["sessions"][0]["start"] = "2pm"
    result = check(T(1), reply(solved([bad], count=1)))
    assert only(result, "format"), result
    assert has(result["format"], "2pm"), result


def test_empty_answer_fails_every_test():
    # From the earlier checker PR: an empty or unparsed answer fails all 5 tests, also test 2.
    for n in range(1, 6):
        assert only(check(T(n), reply({})), "format"), f"test {n} accepted an empty answer"
    # Saying "no solution" out loud, with the right conflict and count, is still correct.
    assert clean(check(T(2), reply(README_ANSWERS[2])))


def test_unreadable_times_are_format_errors():
    # From the earlier checker PR: "noon" and "25:00" are reported, not a crash.
    for bad_time in ("noon", "25:00"):
        bad = TEST1[:-1] + [pick("Regression", "Lecture", "Thu 12:00-14:00")]
        bad[-1]["sessions"][0]["start"] = bad_time
        result = check(T(1), reply(solved([bad], count=1)))
        assert only(result, "format") and has(result["format"], bad_time), result


# ---------- new: normalize before comparing ----------

def test_short_times_are_normalized():
    # "14" means 14:00, so "Wed 14-16" is the real Statistics lecture.
    short = copy.deepcopy(TEST1)
    for p in short:
        for s in p["sessions"]:
            s["start"], s["end"] = s["start"].split(":")[0], s["end"].split(":")[0]
    assert short[0]["sessions"][0] == {"day": "Wed", "start": "14", "end": "16"}
    result = check(T(1), reply(solved([short], count=1)))
    assert clean(result), result


def test_case_and_spaces_are_normalized():
    messy = copy.deepcopy(TEST1)
    messy[0] = {"course": "  statistics ", "part": "LECTURE",
                "sessions": [{"day": " wed", "start": " 14:00 ", "end": "16:00"}]}
    assert clean(check(T(1), reply(solved([messy], count=1))))


def test_session_as_one_string():
    # A model may write a session as "Wed 14-16" instead of a day/start/end dict.
    short = copy.deepcopy(TEST1)
    short[0]["sessions"] = ["Wed 14-16"]
    short[1]["sessions"] = ["thu 10:00 - 12:00"]
    assert clean(check(T(1), reply(solved([short], count=1))))


# ---------- new: completeness ----------

def test_missing_claims_on_tests_4_and_5():
    for n, sched in ((4, TEST4), (5, TEST5)):
        result = check(T(n), reply(solved([sched])))
        assert only(result, "completeness"), (n, result)
        assert has(result["completeness"], "missing claim: days"), (n, result)
        assert has(result["completeness"], "missing claim: waiting_minutes"), (n, result)


def test_missing_count_on_tests_1_to_3():
    for n in (1, 2, 3):
        answer = copy.deepcopy(README_ANSWERS[n])
        answer["claims"] = {}
        result = check(T(n), reply(answer))
        assert only(result, "completeness"), (n, result)
        assert has(result["completeness"], "missing claim: count"), (n, result)


def test_duplicate_schedule_in_test3():
    # 5 real schedules plus a copy of the first one, still claiming 5.
    scheds = test3_schedules()
    result = check(T(3), reply(solved(scheds + [scheds[0]], count=5)))
    assert has(result["completeness"], "duplicate schedule"), result


def test_missing_conflict_on_test2():
    answer = no_solution([], count=0)
    del answer["conflict"]
    result = check(T(2), reply(answer))
    assert only(result, "completeness"), result
    assert has(result["completeness"], "missing conflict"), result


# ---------- new: conflict on test 2 ----------

def test_conflict_order_does_not_matter():
    answer = no_solution(["human factors lecture", " Simulation Tutorial"], count=0)
    assert clean(check(T(2), reply(answer)))


def test_wrong_conflict_on_test2():
    result = check(T(2), reply(no_solution(["Statistics Lecture", "Databases Lecture"], count=0)))
    assert only(result, "accuracy"), result
    assert has(result["accuracy"], "wrong conflict"), result


def test_invented_class_in_conflict_is_hallucination():
    result = check(T(2), reply(no_solution(["Simulation Tutorial", "Physics Lecture"], count=0)))
    assert has(result["hallucination"], "Physics Lecture"), result


# ---------- new: parse_answer on its own ----------

def test_parse_answer_returns_answer_and_format_errors():
    answer, errors = checker.parse_answer(reply(README_ANSWERS[4]))
    assert errors == [] and answer["status"] == "solved", (answer, errors)
    answer, errors = checker.parse_answer("no json here")
    assert answer is None and errors, (answer, errors)


if __name__ == "__main__":
    tests = [(name, fn) for name, fn in globals().items() if name.startswith("test_") and callable(fn)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS  {name}")
        except Exception as e:  # a crash counts as a failure too
            failed += 1
            print(f"FAIL  {name}\n      {type(e).__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
