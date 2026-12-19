"""The rule itself: do any of these classes overlap? Plain Python, no AI."""

DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")


def minutes(time):
    """'9:30' -> 570. A bare hour is a full hour: '14' -> 840."""
    hour, _, minute = time.strip().partition(":")
    hour, minute = int(hour), int(minute or 0)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"not a valid time: {time}")
    return hour * 60 + minute


def clock(total):
    """570 -> '9:30'"""
    return f"{total // 60}:{total % 60:02d}"


def find_clashes(classes):
    """Compare every pair of classes and return the ones that overlap."""
    for c in classes:
        if c["day"] not in DAYS:
            raise ValueError(f"not a valid day: {c['day']}")
        if minutes(c["start"]) >= minutes(c["end"]):
            raise ValueError(f"{c['name']} must end after it starts")

    clashes = []
    for i, a in enumerate(classes):
        for b in classes[i + 1:]:
            start = max(minutes(a["start"]), minutes(b["start"]))
            end = min(minutes(a["end"]), minutes(b["end"]))
            # start == end means back to back, which is fine.
            if a["day"] == b["day"] and start < end:
                clashes.append({"classes": [a["name"], b["name"]], "day": a["day"],
                                "from": clock(start), "to": clock(end)})
    return clashes
