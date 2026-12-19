"""Tests for the rule. Run: python test_clash.py"""
from clash import find_clashes


def c(name, day, start, end):
    return {"name": name, "day": day, "start": start, "end": end}


# Overlap: 11:00 to 12:00.
assert find_clashes([c("Statistics", "Tue", "10:00", "12:00"), c("Simulation", "Tue", "11:00", "13:00")]) == [
    {"classes": ["Statistics", "Simulation"], "day": "Tue", "from": "11:00", "to": "12:00"}]

# Back to back is fine.
assert find_clashes([c("A", "Tue", "9:00", "11:00"), c("B", "Tue", "11:00", "12:00")]) == []

# Same hours on different days is fine.
assert find_clashes([c("A", "Tue", "10:00", "12:00"), c("B", "Wed", "10:00", "12:00")]) == []

# One class inside another.
assert len(find_clashes([c("A", "Sun", "9:00", "13:00"), c("B", "Sun", "10:00", "11:00")])) == 1

# Three classes that all overlap give three pairs.
assert len(find_clashes([c(n, "Mon", "10:00", "12:00") for n in "ABC"])) == 3

# Bad input is an error, never "no clash".
for bad in (c("A", "Tue", "25:00", "26:00"), c("A", "Tue", "12:00", "10:00"), c("A", "Day", "10:00", "12:00")):
    try:
        find_clashes([bad])
    except ValueError:
        continue
    raise AssertionError(f"accepted bad input: {bad}")

print("All tests passed")
