"""Check a proposed timetable against a test in evals/tests/*.json.

Usage:
    from checker import load_test, check
    errors = check(load_test("tests/test5.json"), answer)   # [] means correct

An answer is a dict:
    {"schedules": [schedule, ...],       # required: one per valid option ([] = "no solution")
     "claimed_count": 5,                 # optional: how many valid schedules the model says exist
     "claimed_days": 3,                  # days on campus, required in optimization tests
     "claimed_waiting": 90}              # minutes of waiting, required in optimization tests
A schedule is a list of picks:
    {"course": "Statistics", "part": "Lecture",
     "sessions": [{"day": "Wed", "start": "14:00", "end": "16:00"}]}
"""
import json


# ---------- small helpers ----------

def minutes(hhmm):
    """'9:30' -> 570. A bare hour is a full hour: '14' -> 840."""
    h, _, m = str(hhmm).strip().partition(":")
    h, m = int(h), int(m or 0)
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError(f"not a time: {hhmm}")
    return h * 60 + m


def session_key(s):
    """A session as a comparable tuple: ('Wed', 840, 960)."""
    return (s["day"], minutes(s["start"]), minutes(s["end"]))


def group_key(sessions):
    """A group as a set of sessions, so the order of sessions does not matter."""
    return frozenset(session_key(s) for s in sessions)


def fmt(key):
    day, s, e = key
    return f"{day} {s // 60}:{s % 60:02d}-{e // 60}:{e % 60:02d}"


def load_test(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def required_parts(test):
    """Every (course, part) the student must take, e.g. ('Statistics', 'Lecture')."""
    return [(c["name"], part) for c in test["courses"] for part in c["parts"]]


# ---------- rules ----------

def constraint_errors(key, cons):
    """Which constraints one session breaks."""
    day, s, e = key
    errs = []
    if day in cons.get("days_off", []):
        errs.append(f"{fmt(key)} is on a day off")
    if "earliest_start" in cons and s < minutes(cons["earliest_start"]):
        errs.append(f"{fmt(key)} starts before {cons['earliest_start']}")
    if "latest_end" in cons and e > minutes(cons["latest_end"]):
        errs.append(f"{fmt(key)} ends after {cons['latest_end']}")
    limit = cons.get("day_latest_end", {}).get(day)
    if limit and e > minutes(limit):
        errs.append(f"{fmt(key)} ends after {limit} on {day}")
    return errs


def overlaps(a, b):
    """Same day and the times overlap. Back-to-back (11:00 / 11:00) is fine."""
    return a[0] == b[0] and a[1] < b[2] and b[1] < a[2]


def days_and_waiting(sessions):
    """(days on campus, total minutes waiting between classes) for a list of session keys."""
    by_day = {}
    for day, s, e in sessions:
        by_day.setdefault(day, []).append((s, e))
    waiting = 0
    for times in by_day.values():
        times.sort()
        for (_, end_prev), (start_next, _) in zip(times, times[1:]):
            waiting += max(0, start_next - end_prev)
    return len(by_day), waiting


# ---------- brute force: the answer key ----------

def all_valid_schedules(test):
    """Every valid schedule, as a frozenset of (course, part, group_key).

    Step 1: drop groups that break a constraint (they can never be used).
    Step 2: pick one group per part, recursively, and stop a branch at the first clash.
    """
    cons = test["constraints"]
    options = []  # one list of usable groups per (course, part)
    for c in test["courses"]:
        for part, groups in c["parts"].items():
            usable = [g for g in map(group_key, groups)
                      if not any(constraint_errors(k, cons) for k in g)]
            options.append([(c["name"], part, g) for g in usable])

    results = []

    def build(i, picked, taken):
        if i == len(options):
            results.append(frozenset(picked))
            return
        for course, part, g in options[i]:
            if any(overlaps(a, b) for a in g for b in taken):
                continue  # clash with something already picked: skip this group
            build(i + 1, picked + [(course, part, g)], taken + list(g))

    build(0, [], [])
    return results


def rank(schedule):
    """Sort key for 'fewest days, then least waiting'."""
    return days_and_waiting([k for _, _, g in schedule for k in g])


# ---------- the checker ----------

def time_errors(schedules):
    """Times that cannot be read, such as 'noon' or '25:00'."""
    errors = []
    for n, sch in enumerate(schedules, 1):
        for p in sch:
            for s in p["sessions"]:
                for t in (s["start"], s["end"]):
                    try:
                        minutes(t)
                    except ValueError:
                        errors.append(f"schedule {n}: unreadable time: {p['course']} {p['part']}, '{t}'")
    return errors


def check_schedule(test, schedule):
    """Errors inside one proposed schedule (no answer key needed)."""
    errors = []
    known = {(c["name"], part): {group_key(g) for g in groups}
             for c in test["courses"] for part, groups in c["parts"].items()}

    # group not in the list / duplicate class
    seen = set()
    for p in schedule:
        cp = (p["course"], p["part"])
        g = group_key(p["sessions"])
        if cp not in known or g not in known[cp]:
            times = ", ".join(fmt(k) for k in sorted(g))
            errors.append(f"group not in the list: {p['course']} {p['part']} ({times})")
        if cp in seen:
            errors.append(f"duplicate class: {p['course']} {p['part']} is picked twice")
        seen.add(cp)

    # missing class
    for course, part in required_parts(test):
        if (course, part) not in seen:
            errors.append(f"missing class: {course} {part}")

    # broken constraint
    all_sessions = [(p, session_key(s)) for p in schedule for s in p["sessions"]]
    for p, k in all_sessions:
        for msg in constraint_errors(k, test["constraints"]):
            errors.append(f"broken constraint: {p['course']} {p['part']}, {msg}")

    # clash (check every pair once)
    for i, (p1, k1) in enumerate(all_sessions):
        for p2, k2 in all_sessions[i + 1:]:
            if p1 is not p2 and overlaps(k1, k2):
                errors.append(f"clash: {p1['course']} {p1['part']} {fmt(k1)} "
                              f"and {p2['course']} {p2['part']} {fmt(k2)}")
    return errors


def as_key(schedule):
    """A proposed schedule in the same shape as the brute-force results."""
    return frozenset((p["course"], p["part"], group_key(p["sessions"])) for p in schedule)


def check(test, answer):
    """All errors in an answer. An empty list means the answer is correct."""
    # "No solution" must be said out loud with "schedules": []. A missing list means
    # the model gave no answer (or it could not be parsed), and that is never correct.
    if answer.get("schedules") is None:
        return ["no answer: the \"schedules\" list is missing"]
    schedules = answer["schedules"]
    errors = time_errors(schedules)
    if errors:
        return errors  # the other checks need readable times

    # 1. each schedule on its own
    for n, sch in enumerate(schedules, 1):
        errors += [f"schedule {n}: {e}" for e in check_schedule(test, sch)]

    # 2. claims that must match the answer's own schedule
    if schedules and ("claimed_days" in answer or "claimed_waiting" in answer):
        days, waiting = days_and_waiting([session_key(s) for p in schedules[0] for s in p["sessions"]])
        if answer.get("claimed_days") not in (None, days):
            errors.append(f"wrong claim: says {answer['claimed_days']} days, its schedule has {days}")
        if answer.get("claimed_waiting") not in (None, waiting):
            errors.append(f"wrong claim: says {answer['claimed_waiting']} min waiting, "
                          f"its schedule has {waiting}")

    # 3. compare with the brute-force answer key
    key = all_valid_schedules(test)
    if test["goal"] == "all_valid":
        proposed = {as_key(s) for s in schedules}
        if len(proposed) < len(schedules):
            errors.append(f"duplicate schedule: {len(schedules)} listed, only {len(proposed)} different")
        claimed = answer.get("claimed_count", len(schedules))
        if claimed != len(key) or proposed != set(key):
            errors.append(f"wrong count of valid schedules: answer has {len(proposed)}"
                          f" (claims {claimed}), the correct number is {len(key)}")
    else:  # min_days_then_waiting
        for claim, label in (("claimed_days", "days on campus"), ("claimed_waiting", "waiting time")):
            if schedules and answer.get(claim) is None:
                errors.append(f"missing claim: the answer does not state the {label}")
        best = min(rank(s) for s in key)
        if not schedules:
            errors.append("wrong optimum: no schedule given, but valid schedules exist")
        elif len(schedules) > 1:
            errors.append(f"wrong optimum: asked for one best schedule, got {len(schedules)}")
        elif not check_schedule(test, schedules[0]):  # only rank a schedule that is valid
            got = rank(as_key(schedules[0]))
            if got != best:
                errors.append(f"wrong optimum: {got[0]} days and {got[1]} min waiting, "
                              f"the best is {best[0]} days and {best[1]} min")
    return errors


if __name__ == "__main__":
    # Quick look at the answer keys: python3 checker.py
    import glob, os
    here = os.path.dirname(os.path.abspath(__file__))
    for path in sorted(glob.glob(os.path.join(here, "tests", "*.json"))):
        t = load_test(path)
        key = all_valid_schedules(t)
        line = f"test {t['id']} ({t['name']}): {len(key)} valid schedules"
        if key and t["goal"] != "all_valid":
            ranks = sorted(rank(s) for s in key)
            line += f", best {ranks[0][0]} days / {ranks[0][1]} min, runner-up {ranks[1]}" \
                    f", optima: {ranks.count(ranks[0])}"
        print(line)
