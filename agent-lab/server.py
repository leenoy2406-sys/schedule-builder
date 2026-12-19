"""MCP server with one tool, check_clash. Claude Code starts this file by itself."""
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from typing_extensions import TypedDict  # typing.TypedDict fails here before Python 3.12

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


if __name__ == "__main__":
    mcp.run()
