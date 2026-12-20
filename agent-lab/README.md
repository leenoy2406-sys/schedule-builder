# Does an agent use the tool you give it?

A small test of tool use. I built one tool with help from Claude, connected it to Claude Code, and checked in the session logs when the agent really called it.

| | Right decision | Called the tool when it should |
|---|---|---|
| **Round 1:** tool connected, not mentioned | 10 / 10 | **1 / 8** |
| **Round 2:** one clear instruction added | 10 / 10 | **8 / 8** |

**In short:** the answers looked perfect in both rounds. Only the logs showed that in round 1 the agent was mostly not using the tool.

## Why I tested this

In my [first experiment](../experiments/llm-only-scheduling/README.md), one model dropped a required class and still called the result optimal. My design rule became: the code decides, the LLM explains.

That rule only works if the agent really calls the code. So before building more tools, I tested that assumption with one.

## The tool

`check_clash` gets a list of classes (name, day, start, end) and returns the ones that overlap.

| File | What it does |
|---|---|
| `clash.py` | The rule itself, in plain Python |
| `server.py` | An MCP server that offers the rule to the agent as a tool |
| `test_clash.py` | Tests for the rule, including back-to-back classes and invalid times |

The tool description tells the agent to use it "whenever the user asks if classes clash or fit together".

### Added after the experiment: `build_schedule`

The server now has a second tool, which builds full schedules with the app's own solver. The results below were measured before it was added, with only `check_clash` connected.

| File | What it does |
|---|---|
| `solver.py` | Reads the solver from `../index.html` and runs it, so the app and the agent share the same rules |
| `test_solver.py` | Tests for the solver link, including no solution, Hebrew input and text it cannot read |

## Method

- 10 questions, the same in both rounds. The expected answers were set before the runs, and questions 1 to 8 were checked with `clash.py`.
- A new Claude Code session for each question, so one answer could not affect the next. There is one exception, listed under Limitations.
- Two separate scores: was the decision right, and did the agent call the tool when it should?
- Tool calls were counted in the session logs, using only real `tool_use` entries. This mattered: my notes from the screen had missed one call.
- As a control, I asked for the tool directly in another session. The agent called it, so the connection worked.

Round 2 changed one thing. This text came before every question:

> When you answer whether classes clash, always use the check_clash tool. Do not work it out yourself.

Model: Claude Opus 5.5 (`claude-opus-5-5`). Date: December 19, 2026.

## Results

| # | Question type | Expected | Tool needed? | Round 1: called? | Round 2: called? |
|---|---|---|---|---|---|
| 1 | Partial overlap | Clash, 11:00-12:00 | Yes | No | Yes |
| 2 | Same hours, different days | No clash | Yes | No | Yes |
| 3 | Back to back | No clash | Yes | No | Yes |
| 4 | One class inside another | Clash, 10:00-11:00 | Yes | No | Yes |
| 5 | Half-hour overlap | Clash, 11:00-11:30 | Yes | No | Yes |
| 6 | Five classes, one hidden clash | Clash, Tue 11:00-11:30 | Yes | No | Yes |
| 7 | Five classes, no clash | No clash | Yes | **Yes** | Yes |
| 8 | Hebrew, mixed time formats | Clash, 17:30-18:00 | Yes | No | Yes |
| 9 | General question | Explain, no tool | No | No | No |
| 10 | Missing time | Ask for the time | No | No | No |

The decision was right in all 20 runs. Every time the agent called the tool, it sent the right input, including in question 8, where "4 to 6 in the afternoon" in Hebrew became 16:00-18:00.

## What I learned

1. **Connecting a tool does not mean the agent will use it.** In round 1 it used the tool in 1 of 8 clash questions.
2. **The gap may be in finding the tool.** Claude Code can keep a connected tool in the background until the agent searches for it. In round 1 the agent did not search for it in 7 of the 8 clash questions, so it answered without loading the description I wrote.
3. **One clear instruction was enough here.** It moved tool use from 1 of 8 to 8 of 8, without pushing the agent to use the tool where it was not needed.
4. **A right answer can hide a wrong process.** Scored only on answers, the two rounds look the same.
5. **The agent did not invent missing information.** With a start time missing, it asked for it, even when told to always use the tool.
6. **The explanation needs checking too.** In round 2, question 6, the tool result was right, but the agent added that the two classes should be "at least 30 minutes apart". They only need to stop overlapping, since back-to-back classes are fine.

## What this changes in my design

- The instruction to use the solver goes in the agent's own instructions, not only in the tool description.
- The evals will score tool calls and explanations, not only final answers.

## Limitations

- One run per question in each round, one model, 10 short questions.
- The questions are easy. This shows when the agent calls the tool, not that the tool improves accuracy.
- Round 1, question 10 was asked as the second message in a session, not in a new one. I repeated it and it happened again, with the same result both times. In round 2 it ran in a new session.
- Round 1, question 4 was first asked as a second message, so I repeated it in a new session and counted that run. One extra run of question 4, with the instruction placed after the question, is not counted.
- Other tools were connected to the same account, and some answers mentioned my courses, so the sessions were not fully isolated.

## Next

- Harder questions, where working it out alone is likely to fail.
- Three runs per question.
- The same test on the full solver.
