"""MCP server with two tools, check_clash and build_schedule. Claude Code starts this file by itself."""
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from typing_extensions import TypedDict  # typing.TypedDict fails here before Python 3.12

import solver
from clash import find_clashes

mcp = MCPServer("schedule-tools")


class ClassTime(TypedDict):
    name: str
    day: Literal["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    start: str
    end: str


# The text under the function is what the model reads to decide when to use the tool.
@mcp.tool()
def check_clash(classes: list[ClassTime]) -> dict:
    """Check whether classes in a weekly schedule overlap.

    Use this whenever the user asks if classes clash or fit together.
    Pass all the classes in one call. Times are 24-hour, like "14:00".
    Back-to-back classes (one ends at 11:00, the next starts at 11:00) do not clash.
    """
    try:
        clashes = find_clashes(classes)
    except ValueError as error:
        raise ToolError(str(error))  # the model sees the reason and can fix its input
    return {"has_clash": bool(clashes), "clashes": clashes}


@mcp.tool()
def build_schedule(
    courses: str,
    fixed: str = "",
    earliest_start: str = "7:00",
    latest_end: str = "22:00",
    free_days: list[Literal["Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]] = [],
    free_days_flexible: bool = False,
    time_of_day: Literal["any", "morning", "late"] = "any",
    fewer_days: bool = False,
    no_gaps: bool = False,
    preferred_lecturers: list[str] = [],
    avoided_lecturers: list[str] = [],
    ignore_breaks: bool = False,
) -> dict:
    """Build the best weekly schedules from course groups, using the Schedule Builder solver.

    Use this whenever the user asks to build, choose or improve a schedule. Do not work it out yourself.

    courses: a course name on its own line, then one line per part. Separate groups with |,
    sessions of the same group with a comma, and put the lecturer in brackets. Example:
        Calculus 1
        Lecture: Sun 10-12, Tue 10-12 (Cohen) | Mon 14-16 (Levi)
        Tutorial: Wed 8-9 | Thu 12-13
    fixed: other commitments, one per line, like "Work: Thu 9-17". Classes never overlap them.
    Days are Sun to Fri. Use 24-hour times. English and Hebrew both work.
    free_days are a hard rule unless free_days_flexible is true.
    ignore_breaks: by default, long days with no 30-minute break score lower. Set it to true only when the user
    does not mind such days, for example when they want as little waiting time as possible.

    Returns up to 5 schedules, best first. If found is false, reasons and suggestions say why and what to change.
    Always tell the user about input_problems (text that was not read), and if search_complete is false,
    say that not every combination was checked.
    """
    try:
        return solver.build_schedule(courses, fixed, earliest_start, latest_end, free_days, free_days_flexible,
                                     time_of_day, fewer_days, no_gaps, preferred_lecturers, avoided_lecturers,
                                     ignore_breaks)
    except ValueError as error:
        raise ToolError(str(error))


if __name__ == "__main__":
    mcp.run()
