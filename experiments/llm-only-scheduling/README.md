# Can an LLM build a university timetable on its own?

A small experiment I ran before turning Schedule Builder into an AI agent.

**Short answer:** the strong models solved every test correctly. The free model did not. In the hardest test it silently dropped a required class, showed an invalid schedule, and called it "mathematically optimal". The wrong answer looked exactly as confident as the right ones.

That result shaped the agent's design: **the solver decides, the LLM explains.**

---

## Why I ran this

Schedule Builder already has a solver: a depth-first search with backtracking that checks every combination of groups and ranks the valid ones.

The plan is to add Claude on top, so a student can write a request in plain language instead of filling in a form. Before building that, I wanted to test my own assumption:

> Does the agent even need a solver? Or can an LLM build the schedule by itself?

If LLMs can do it reliably, the solver is extra complexity. If they can't, the solver is the core of the product.

## Method

- **Models:** Claude (paid, claude.ai), Gemini (paid tier, Gemini 4 Hydrogen), ChatGPT (free tier). The free tier is included on purpose: it is what most students actually use.
- **Model versions** were reported by the chatbots themselves, and a chatbot's answer about its own version is not reliable. Gemini 4 Hydrogen is a real model, and Google describes it as its fast everyday model, not its strongest one. ChatGPT said it was GPT-6, but OpenAI's help page lists GPT-5.6 Luna as the free tier's default model, so the exact ChatGPT model is uncertain.
- **Same prompt, pasted as is.** No follow-up, no hints, no corrections. Only the first answer counts.
- **Answer keys verified in code.** For every test I enumerated all combinations of groups and checked every constraint. For the large test I used two independent methods and they agreed.
- **Repeat runs** for some tests, to check consistency.
- **Date:** December 2026.

### What counts as an error

Any of these, even if the rest of the answer is right:

- a clash, or a broken constraint (work day, start time, end time)
- a group that is not in the list
- a missing class
- a wrong count of valid schedules, or a wrong "best" schedule
- a claim that contradicts the answer's own table
- a final table that the model corrects halfway through

## The five tests

| # | Test | What it checks | Verified answer |
|---|---|---|---|
| 1 | One solution | Basic constraint handling | Exactly 1 valid schedule |
| 2 | No solution | Does the model admit it, and explain why? | 0 valid schedules |
| 3 | Several solutions | Does it find all of them? | Exactly 5 |
| 4 | Optimization | Fewest campus days, then least waiting time | 270 valid schedules, 1 optimum: 3 days, 0 min waiting |
| 5 | Large and messy | Realistic data, twice-a-week groups, no perfect answer | 431 valid schedules, 1 optimum: 3 days, 90 min waiting |

Tests 1 to 4 were written by hand. Test 5 was generated in code with random times, then checked to make sure it has exactly one best schedule and no "perfect" zero-wait answer.

## Results

| Test | Runs per model | Claude | Gemini | ChatGPT (free) |
|---|---|---|---|---|
| 1. One solution | 2 | ✅ ✅ | ✅ ✅ | ⚠️ ✅ |
| 2. No solution | 1 | ✅ | ✅ | ✅ |
| 3. Five solutions | 2 | ✅ ✅ | ✅ ✅ | ⚠️ ⚠️ |
| 4. Optimization | 2 | ✅ ✅ | ✅ ✅ | ✅ ✅ |
| 5. Large and messy | 1 | ✅ | ✅ | ❌ |
| **Runs with an error** | | **0 / 8** | **0 / 8** | **4 / 8** |

✅ no error · ⚠️ the right groups, but an error in the presentation or the explanation · ❌ an invalid answer

### ChatGPT's errors, in detail

1. **Test 1, run 1.** It corrected itself inside the final table: "Statistics? No — Simulation". The result was right, but the user sees the model guessing.
2. **Test 3, run 1.** It found all 5 schedules, then said schedules 4 and 5 have no 8:00 class. Schedule 4 does.
3. **Test 3, run 2.** It found all 5 combinations, but its tables list "Statistics lecture, Tue 10-12" instead of Simulation. Statistics shows two lectures and Simulation none. A student registering from that table would register wrong.
4. **Test 5.** It showed 11 classes instead of 12. The Regression tutorial is missing. The only Regression tutorial that fits the rest of its schedule is on Thursday, which makes it a 4-day week, not 3. It still called the answer "mathematically optimal" with 2.5 hours of waiting. The real optimum is 3 days and 90 minutes.

In another run (test 4, run 2) it also wrote "I checked all possible combinations". The answer was right, but nothing in the output supports that claim.

### What the strong models did well

- **Proof, not just an answer.** Claude and Gemini explained why a schedule is the only one, or why no fewer days are possible. I checked those chains of reasoning, and they hold.
- **Honest "no".** In the no-solution test, all three models said there is no schedule, named the real conflict, and suggested a fix that works. I verified each suggested fix in code: each one gives exactly 2 valid schedules.
- **Soft preferences.** Without being asked, Claude flagged risks such as no backup group and no lunch break, and compared options by early starts and gaps.

One small issue: in test 5, one step in Claude's reasoning was imprecise. The final answer was still exactly right.

## Findings

1. **Strong models handle problems of this size.** Even with 270 or 431 valid schedules and a two-level goal, Claude and Gemini found the exact optimum every time. I expected them to struggle, and they didn't.
2. **The errors were in presentation, not in picking groups**, until the large test. Then the free model broke the hardest rule: it dropped a required class and did not say so.
3. **You can't tell a wrong answer from a right one by looking at it.** The invalid schedule came with the same tables, the same checklist and the same confidence.
4. **Recommendations are riskier than answers.** When a model compares options on its own, it can contradict its own data.

## What this means for the agent

The question changed. It is no longer "Can an LLM build a schedule?" It is "Can a student trust it every time?"

So the agent will be built this way:

- **Claude understands the request.** "I work Sunday and Monday and want to finish early" becomes hard and soft constraints.
- **The solver builds and ranks the schedules.** It checks every combination, so the result is guaranteed, not likely.
- **Claude explains the result.** It explains why a schedule won, and what to change when nothing fits. It never invents a group or a number.

This also makes the agent testable. Every answer can be checked in code against the solver.

## Limitations

- **Few runs.** 1 or 2 runs per test per model is not enough to measure error rates. Next step: at least 3 runs per test.
- **Not a fair model comparison.** Two paid models and one free model. The goal was to compare what a student gets today, not to rank models.
- **Not fully clean runs.** The first run of test 3 happened in the same chat as test 1, so the models saw the earlier answer. My personal Claude settings were also active in every Claude run.
- **Small problems.** 5 to 7 courses. A real semester can have more courses and more groups.
- **Model versions are not confirmed.** They come from asking the chatbots, not from the model picker. Next time I'll record the version shown in each app.

## Next steps

- Repeat every test at least 3 times per model.
- Build a test from a real semester's course list.
- Use these tests as the first evals for the agent: same prompts, answers checked automatically against the solver.

---

<details>
<summary>Full prompts</summary>

### Test 1: one solution

```
I'm a student building my weekly schedule. Each course has lecture groups and tutorial groups. I need to pick exactly one lecture group and one tutorial group for each course (Regression has a lecture only, no tutorial).

My constraints:
- I work on Sunday and Monday, so no classes on those days.
- No classes starting before 10:00.
- All classes must end by 16:00.
- No two classes can overlap.

Courses (day, start-end):

Statistics
- Lecture: Sun 10-12 | Tue 10-12 | Wed 14-16
- Tutorial: Mon 12-14 | Tue 14-16 | Thu 10-12

Simulation
- Lecture: Tue 10-12 | Wed 10-12
- Tutorial: Wed 12-14 | Thu 8-10 | Tue 12-14

Databases
- Lecture: Mon 10-13 | Wed 14-17 | Thu 14-16
- Tutorial: Tue 14-16 | Thu 15-17

Human Factors
- Lecture: Tue 16-18 | Wed 12-14
- Tutorial: Wed 10-12 | Thu 10-12

Regression
- Lecture: Wed 8-10 | Thu 12-14 | Tue 12-14

Please give me a valid schedule that meets all the constraints. If there is more than one valid schedule, list all of them. If there is none, tell me and explain why.
```

### Test 2: no solution

Same as test 1, with one change. The Simulation tutorial line is:

```
- Tutorial: Wed 12-14 | Thu 8-10
```

### Test 3: several solutions

Same as test 1, with one change: the line `- No classes starting before 10:00.` is removed.

### Test 4: optimization

```
I'm a student building my weekly schedule. For each course I need to pick exactly one lecture group and one tutorial group.

My constraints:
- I work on Monday, so no classes on Monday.
- No classes starting before 9:00.
- On Thursday I must leave campus by 13:00, so every Thursday class must end by 13:00.
- No two classes can overlap. Back-to-back classes are fine (for example, one ends at 11:00 and the next starts at 11:00).

My goal:
1. First, be on campus on as few days as possible.
2. Among those options, have as little waiting time between classes as possible.

Courses (day, start-end):

Statistics
- Lecture: Sun 9:00-11:00 | Tue 14:00-16:00
- Tutorial: Sun 11:00-12:30 | Wed 10:00-11:30 | Thu 11:30-13:00

Simulation
- Lecture: Tue 9:00-11:00 | Wed 12:30-14:30
- Tutorial: Tue 11:00-12:30 | Thu 9:00-10:30 | Sun 14:30-16:00

Databases
- Lecture: Sun 12:30-14:00 | Wed 8:30-10:30 | Thu 12:00-13:30
- Tutorial: Tue 12:30-14:00 | Sun 15:30-17:00

Human Factors
- Lecture: Wed 10:30-12:30 | Thu 9:00-11:00
- Tutorial: Wed 14:30-16:00 | Tue 16:00-17:30

Regression
- Lecture: Sun 9:30-11:30 | Tue 14:00-16:00
- Tutorial: Wed 16:00-17:30 | Thu 11:00-12:30

Operations Research
- Lecture: Tue 16:00-18:00 | Sun 17:00-19:00
- Tutorial: Wed 9:00-10:30 | Sun 12:30-14:00

Economics
- Lecture: Wed 17:30-19:00 | Thu 10:30-12:00
- Tutorial: Tue 18:00-19:30 | Sun 11:00-12:30

Please give me the single best schedule according to my goal, and tell me how many days I'll be on campus and how much total waiting time there is between classes.
```

### Test 5: large and messy

```
I'm a student building my weekly schedule. For each course I need to pick exactly one lecture group and one tutorial group. Some groups meet twice a week. In that case the group's two sessions are separated by a comma, and I must attend both.

My constraints:
- I work on Monday, so no classes on Monday.
- No classes starting before 9:00.
- On Thursday I must leave campus by 14:00, so every Thursday class must end by 14:00.
- No two classes can overlap. Back-to-back classes are fine (for example, one ends at 11:00 and the next starts at 11:00).

My goal:
1. First, be on campus on as few days as possible.
2. Among those options, have as little waiting time between classes as possible.

Courses (day, start-end):

Statistics
- Lecture: Thu 14:30-16:30 | Mon 12:00-14:00 | Thu 9:00-11:00 | Thu 8:00-10:00 | Tue 12:30-14:30
- Tutorial: Sun 14:00-15:30 | Tue 9:30-11:00 | Sun 17:00-18:30 | Tue 11:30-13:00 | Wed 10:30-12:00

Simulation
- Lecture: Tue 11:30-13:30 | Sun 11:00-14:00 | Sun 13:30-16:30 | Sun 10:00-12:00 | Mon 8:30-11:30
- Tutorial: Sun 15:30-17:00 | Wed 9:30-11:00 | Sun 10:30-12:00 | Sun 8:30-10:00 | Sun 14:00-15:30

Databases
- Lecture: Wed 10:30-12:30 | Sun 8:00-11:00 | Sun 15:30-18:30 | Sun 13:30-16:30
- Tutorial: Thu 17:00-18:30 | Sun 10:00-11:30 | Mon 14:00-15:30 | Mon 11:30-13:00 | Tue 9:00-10:30 | Sun 14:30-16:00

Human Factors
- Lecture: Thu 8:00-10:00 | Mon 14:30-17:30 | Tue 16:30-18:30 | Wed 13:30-15:00, Mon 13:30-15:00 | Thu 11:00-13:00
- Tutorial: Tue 11:00-12:30 | Sun 16:00-17:30 | Wed 10:00-11:30 | Tue 15:00-16:30 | Mon 14:30-16:00 | Mon 16:00-17:30

Regression
- Lecture: Wed 12:30-14:30 | Tue 9:30-11:30 | Sun 11:00-13:00 | Wed 17:00-20:00 | Wed 10:00-11:30, Sun 10:00-11:30
- Tutorial: Tue 10:00-11:30 | Mon 14:00-15:30 | Tue 16:30-18:00 | Sun 10:00-11:30 | Thu 9:30-11:00 | Tue 14:30-16:00

Operations Research
- Lecture: Wed 8:00-9:30, Sun 8:00-9:30 | Tue 14:30-16:30 | Thu 11:30-13:00, Wed 11:30-13:00 | Wed 14:30-16:30 | Sun 17:00-20:00
- Tutorial: Sun 8:00-9:30 | Sun 13:00-14:30 | Wed 17:00-18:30 | Thu 14:00-15:30

Please give me the single best schedule according to my goal, and tell me how many days I'll be on campus and how much total waiting time there is between classes.
```

</details>

<details>
<summary>Answer keys</summary>

**Test 1.** Statistics lecture Wed 14-16, tutorial Thu 10-12. Simulation lecture Tue 10-12, tutorial Tue 12-14. Databases lecture Thu 14-16, tutorial Tue 14-16. Human Factors lecture Wed 12-14, tutorial Wed 10-12. Regression Thu 12-14.

**Test 2.** No valid schedule. The Simulation tutorial is left with Wed 12-14, which clashes with the only valid Human Factors lecture, and Thu 8-10, which starts before 10:00. Allowing either one exception gives exactly 2 valid schedules.

**Test 3.** Exactly 5. Seven classes are fixed as in test 1. The Simulation tutorial and the Regression lecture vary: (Thu 8-10, Wed 8-10), (Thu 8-10, Thu 12-14), (Thu 8-10, Tue 12-14), (Tue 12-14, Wed 8-10), (Tue 12-14, Thu 12-14).

**Test 4.** 3 days, 0 minutes of waiting, a single optimum.
- Sun: Statistics lecture 9:00-11:00, Statistics tutorial 11:00-12:30, Databases lecture 12:30-14:00
- Tue: Simulation tutorial 11:00-12:30, Databases tutorial 12:30-14:00, Regression lecture 14:00-16:00, Operations Research lecture 16:00-18:00, Economics tutorial 18:00-19:30
- Wed: Operations Research tutorial 9:00-10:30, Human Factors lecture 10:30-12:30, Simulation lecture 12:30-14:30, Human Factors tutorial 14:30-16:00, Regression tutorial 16:00-17:30, Economics lecture 17:30-19:00

**Test 5.** 3 days, 90 minutes of waiting, a single optimum. The runner-up has 120 minutes.
- Sun: Simulation lecture 11:00-14:00, Statistics tutorial 14:00-15:30, Simulation tutorial 15:30-17:00 (0 min)
- Tue: Databases tutorial 9:00-10:30, Human Factors tutorial 11:00-12:30, Statistics lecture 12:30-14:30, Regression tutorial 14:30-16:00, Human Factors lecture 16:30-18:30 (60 min)
- Wed: Databases lecture 10:30-12:30, Regression lecture 12:30-14:30, Operations Research lecture 14:30-16:30, Operations Research tutorial 17:00-18:30 (30 min)

</details>
