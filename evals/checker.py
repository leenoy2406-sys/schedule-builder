"""Check a model's reply against a test in evals/tests/*.json.

Usage:
    from checker import load_test, check
    result = check(load_test("tests/test5.json"), reply_text)
    # {"format": [...], "accuracy": [...], "completeness": [...], "hallucination": [...]}
    # all four lists empty means the answer is correct

The reply is the model's raw text. It must hold a ```json block (the last one counts):
    {"status": "solved",                 # or "no_solution"
     "schedules": [schedule, ...],       # one schedule per valid option ([] with "no_solution")
     "claims": {"count": 5},             # all_valid tests: how many valid schedules exist
               # or {"days": 3, "waiting_minutes": 90} for min_days_then_waiting tests
     "conflict": ["Simulation Tutorial", "Human Factors Lecture"]}  # with "no_solution"
A schedule is a list of picks:
    {"course": "Statistics", "part": "Lecture",
     "sessions": [{"day": "Wed", "start": "14:00", "end": "16:00"}]}
A session may also be one string, "Wed 14-16". Times like "14" mean 14:00.
Case and extra spaces in names are ignored.
"""
import json
import re


# ---------- small helpers ----------

def minutes(hhmm):
    """'9:30' -> 570"""
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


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


# ---------- reading the reply ----------

GROUPS = ("format", "accuracy", "completeness", "hallucination")
STATUSES = ("solved", "no_solution")


def squash(text):
    """'  Human   factors ' -> 'human factors' (for comparing names)."""
    return " ".join(text.split()).casefold()


def norm_time(t):
    """'14' -> '14:00', ' 9:30 ' -> '9:30'. None if it is not a time."""
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", t.strip()) if isinstance(t, str) else None
    if not m or int(m.group(1)) > 24 or int(m.group(2) or 0) > 59:
        return None
    return f"{int(m.group(1))}:{m.group(2) or '00'}"


def norm_session(s, where, errors):
    """A session dict or 'Wed 14-16' -> {'day': 'Wed', 'start': '14:00', 'end': '16:00'}."""
    if isinstance(s, str):
        m = re.fullmatch(r"\s*(\S+)\s+(\S+)\s*-\s*(\S+)\s*", s)
        if not m:
            errors.append(f"{where}: cannot read session {s!r}")
            return None
        s = dict(zip(("day", "start", "end"), m.groups()))
    if not isinstance(s, dict) or not all(isinstance(s.get(k), str) for k in ("day", "start", "end")):
        errors.append(f"{where}: a session needs day, start and end, got {s!r}")
        return None
    start, end = norm_time(s["start"]), norm_time(s["end"])
    for raw, t in ((s["start"], start), (s["end"], end)):
        if t is None:
            errors.append(f"{where}: bad time {raw!r}")
    day = s["day"].strip()[:3].capitalize()  # ' wed', 'Wednesday' -> 'Wed'
    return {"day": day, "start": start, "end": end} if start and end else None


def last_json_text(text):
    """The JSON text in a reply. None if there is none.

    1. the last ```json block
    2. else the last other ``` block that starts with "{"
    3. else the outermost {...} in the text
    """
    # Each match is one whole block (opening fence, language, body, closing fence),
    # so a closing fence is never read as the start of a new block.
    blocks = re.findall(r"```([\w+-]*)[ \t]*\n(.*?)```", text, re.DOTALL)
    json_blocks = [body for lang, body in blocks if lang.lower() == "json"]
    if json_blocks:
        return json_blocks[-1]
    other = [body for lang, body in blocks if body.lstrip().startswith("{")]
    if other:
        return other[-1]
    if "{" in text and "}" in text:
        return text[text.index("{"): text.rindex("}") + 1]
    return None


def parse_answer(text):
    """Read the answer from a model's reply. Returns (answer, format_errors).

    answer is None when the reply cannot be read. Bad or missing JSON is a format error;
    it is never taken to mean "no solution".
    """
    if isinstance(text, dict):
        data = text
    else:
        raw = last_json_text(text or "")
        if raw is None:
            return None, ["no JSON block found in the reply"]
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            return None, [f"invalid JSON: {e}"]
    if not isinstance(data, dict):
        return None, ["the JSON must be an object with status, schedules, claims, conflict"]

    errors = []
    status = data.get("status")
    if status not in STATUSES:
        errors.append(f"status must be \"solved\" or \"no_solution\", got {status!r}")

    schedules = data.get("schedules")
    if not isinstance(schedules, list) or not all(isinstance(s, list) for s in schedules):
        errors.append("schedules must be a list of schedules (each a list of picks)")
        schedules = []
    clean = []
    for n, sch in enumerate(schedules, 1):
        picks = []
        for p in sch:
            where = f"schedule {n}"
            if not (isinstance(p, dict) and isinstance(p.get("course"), str)
                    and isinstance(p.get("part"), str) and isinstance(p.get("sessions"), list)):
                errors.append(f"{where}: a pick needs course, part and sessions, got {p!r}")
                continue
            sessions = [norm_session(s, where, errors) for s in p["sessions"]]
            picks.append({"course": " ".join(p["course"].split()),
                          "part": " ".join(p["part"].split()),
                          "sessions": [s for s in sessions if s]})
        clean.append(picks)

    if status == "solved" and not clean:
        errors.append("status is \"solved\" but no schedule is given")
    if status == "no_solution" and clean:
        errors.append("status is \"no_solution\" but schedules are given")

    claims = data.get("claims", {})
    if not isinstance(claims, dict):
        errors.append("claims must be an object")
        claims = {}
    for k, v in claims.items():
        if k in ("count", "days", "waiting_minutes") and (not isinstance(v, int) or isinstance(v, bool)):
            errors.append(f"claim {k} must be a whole number, got {v!r}")

    conflict = data.get("conflict")
    if conflict is not None and not (isinstance(conflict, list)
                                     and all(isinstance(c, str) for c in conflict)):
        errors.append("conflict must be a list of class names")

    if errors:
        return None, errors
    return {"status": status, "schedules": clean, "claims": claims, "conflict": conflict}, []


# ---------- the checker ----------

def canonical_names(test, schedule):
    """Swap 'statistics' / 'LECTURE' for the test's own spelling. Unknown names stay as given."""
    courses = {squash(c["name"]): c for c in test["courses"]}
    out = []
    for p in schedule:
        c = courses.get(squash(p["course"]))
        course, part = p["course"], p["part"]
        if c:
            course = c["name"]
            part = {squash(x): x for x in c["parts"]}.get(squash(part), part)
        out.append({**p, "course": course, "part": part})
    return out


def check_schedule(test, schedule):
    """Errors inside one proposed schedule, as (group, message) pairs."""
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
            errors.append(("hallucination", f"group not in the list: {p['course']} {p['part']} ({times})"))
        if cp in seen:
            errors.append(("accuracy", f"duplicate class: {p['course']} {p['part']} is picked twice"))
        seen.add(cp)

    # missing class
    for course, part in required_parts(test):
        if (course, part) not in seen:
            errors.append(("completeness", f"missing class: {course} {part}"))

    # broken constraint
    all_sessions = [(p, session_key(s)) for p in schedule for s in p["sessions"]]
    for p, k in all_sessions:
        for msg in constraint_errors(k, test["constraints"]):
            errors.append(("accuracy", f"broken constraint: {p['course']} {p['part']}, {msg}"))

    # clash (check every pair once)
    for i, (p1, k1) in enumerate(all_sessions):
        for p2, k2 in all_sessions[i + 1:]:
            if p1 is not p2 and overlaps(k1, k2):
                errors.append(("accuracy", f"clash: {p1['course']} {p1['part']} {fmt(k1)} "
                                           f"and {p2['course']} {p2['part']} {fmt(k2)}"))
    return errors


def as_key(schedule):
    """A proposed schedule in the same shape as the brute-force results."""
    return frozenset((p["course"], p["part"], group_key(p["sessions"])) for p in schedule)


def check(test, reply):
    """All errors in a model's reply, grouped. All four lists empty means correct."""
    result = {g: [] for g in GROUPS}
    answer, format_errors = parse_answer(reply)
    if format_errors:
        result["format"] = format_errors
        return result

    def add(group, msg):
        result[group].append(msg)

    schedules = [canonical_names(test, s) for s in answer["schedules"]]
    claims = answer["claims"]

    # 1. each schedule on its own
    for n, sch in enumerate(schedules, 1):
        for group, msg in check_schedule(test, sch):
            add(group, f"schedule {n}: {msg}")

    # 2. the claims this goal needs, and they must match the answer's own schedule
    needed = ("count",) if test["goal"] == "all_valid" else ("days", "waiting_minutes")
    for k in needed:
        if k not in claims:
            add("completeness", f"missing claim: {k}")
    if schedules and test["goal"] != "all_valid":
        days, waiting = days_and_waiting([session_key(s) for p in schedules[0] for s in p["sessions"]])
        if claims.get("days", days) != days:
            add("hallucination", f"wrong claim: says {claims['days']} days, its schedule has {days}")
        if claims.get("waiting_minutes", waiting) != waiting:
            add("hallucination", f"wrong claim: says {claims['waiting_minutes']} min waiting, "
                                 f"its schedule has {waiting}")

    # 3. compare with the brute-force answer key
    key = set(all_valid_schedules(test))
    if test["goal"] == "all_valid":
        proposed = [as_key(s) for s in schedules]
        for n, k in enumerate(proposed, 1):
            if k in proposed[:n - 1]:
                add("completeness", f"duplicate schedule: schedule {n} repeats "
                                    f"schedule {proposed.index(k) + 1}")
        if "count" in claims and claims["count"] != len(key):
            add("accuracy", f"wrong count of valid schedules: answer claims {claims['count']}, "
                            f"the correct number is {len(key)}")
        left_out = key - set(proposed)
        if left_out:
            add("completeness", f"missing valid schedule: {len(left_out)} of the {len(key)} "
                                f"valid schedules are not listed")
        if schedules and not key:
            add("hallucination", "schedule given, but no valid schedule exists")
    else:  # min_days_then_waiting
        if not schedules:
            if key:
                add("accuracy", "wrong optimum: no schedule given, but valid schedules exist")
        elif len(schedules) > 1:
            add("accuracy", f"wrong optimum: asked for one best schedule, got {len(schedules)}")
        elif not check_schedule(test, schedules[0]):  # only rank a schedule that is valid
            best = min(rank(s) for s in key)
            got = rank(as_key(schedules[0]))
            if got != best:
                add("accuracy", f"wrong optimum: {got[0]} days and {got[1]} min waiting, "
                                f"the best is {best[0]} days and {best[1]} min")

    # 4. "no solution" must be true, and must name the right conflict
    if answer["status"] == "no_solution" and key:
        add("accuracy", f"wrong status: says no_solution, but {len(key)} valid schedules exist")
    if answer["status"] == "no_solution" and "expected_conflict" in test:
        given = answer["conflict"]
        if given is None:
            add("completeness", "missing conflict: a no_solution answer must say which classes clash")
        else:
            real = {squash(f"{c['name']} {part}") for c in test["courses"] for part in c["parts"]}
            for c in given:
                if squash(c) not in real:
                    add("hallucination", f"conflict names a class not in the test: {c}")
            if {squash(c) for c in given} != {squash(c) for c in test["expected_conflict"]}:
                add("accuracy", f"wrong conflict: says {given}, "
                                f"expected {test['expected_conflict']}")
    return result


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
