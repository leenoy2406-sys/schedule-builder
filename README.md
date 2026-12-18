# Schedule Builder

**Build a weekly university timetable that actually works for you.**
Enter your courses and their groups. Schedule Builder checks every combination,
throws out the clashes, and shows your 5 best weeks, ranked by what you care about.

**Live app:** https://leenoy2406-sys.github.io/schedule-builder/
(the AI assistant and mic work when the app is opened on claude.ai)

![Main screen: best schedule with score, badges and week grid](docs/screenshots/main.png)
<!-- TODO: add screenshot (desktop, 1280px wide) -->

---

## The problem

Every semester, students build their timetable by hand.
Each course has several lecture and tutorial groups. Each group meets at different times.
Add work shifts, workouts and "no classes on Friday", and the number of options explodes.

Doing it on paper is slow and error-prone:
- You miss a clash and find out on registration day.
- You settle for a week full of gaps because you never saw the better option.
- When nothing fits, you don't know *why*, or what to give up.

## Who it's for

- **University students** planning next semester, especially in programs with many
  groups per course (engineering, industrial engineering, information systems).
- **Students with a job or fixed hobbies** who need classes to fit around them.
- **Study groups** who want to find shared free time for group work.
- **Hebrew and English speakers.** The interface is in English. Course input accepts
  Hebrew day names and letters too.

## Key features

| Feature | What it does |
|---|---|
| **Best 5 schedules** | Checks every clash-free combination and ranks them with a 0-100 match score. |
| **Your preferences** | Early or late, fewest campus days, fewest gaps, start and finish hours, free days, lecturers to pick or avoid. |
| **Hard free days** | "Days to keep free" really stay free. Switch to "Nice to have" if you're flexible. |
| **"Why nothing fits"** | When no schedule works, it says why in plain words ("Algebra group 2 clashes with your fixed Work, Monday 9-17") and suggests what to change. Time and free-day fixes are one click. |
| **Live input preview** | "What I understood" shows how each line was read. Ignored lines trigger a red warning, so you never trust an incomplete schedule. |
| **Flexible time formats** | `10-12`, `10:30-12`, `4pm-6pm`, `9 to 11`, `ב 10-12`, `שני 14:00 עד 16:00` |
| **Export to calendar** | Downloads an `.ics` file of weekly recurring events for your semester dates. Works with Google Calendar, Outlook and Apple Calendar. |
| **Share a link** | Sends your schedule to a friend inside a link. Nothing is uploaded. |
| **Compare with friends** | Paste up to 3 friends' links. Green bands show when you're all free. |
| **AI assistant** *(on claude.ai)* | Describe your week in plain English or Hebrew, by text or voice, and it fills in the form. Paste or screenshot your university timetable and it organizes it. |
| **Make it yours** | Colors and icons per course, 7 palettes, 8 fonts, dark mode. |
| **Badges** | Zero gaps, Long weekend, Early bird and more. Small wins, with confetti. |

<table>
<tr>
<td><img src="docs/screenshots/explain.png" alt="Why nothing fits: reasons and suggestions"><br><sub>Why nothing fits <!-- TODO --></sub></td>
<td><img src="docs/screenshots/preview.png" alt="Live input preview with a red warning"><br><sub>Live input preview <!-- TODO --></sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/compare.png" alt="Free together bands with a friend"><br><sub>Free together <!-- TODO --></sub></td>
<td><img src="docs/screenshots/mobile.png" alt="Mobile view" width="260"><br><sub>Mobile <!-- TODO --></sub></td>
</tr>
</table>

## How to use it

1. **Open the app:** the live link above, or download `index.html` and open it in a browser.
2. Click **Start my own schedule**.
3. **Add your courses.** Course name on one line, then one line per part:
   ```
   Linear Regression Models
   Lecture: Sun 10-12, Tue 10-12 (Cohen) | Mon 16-18, Wed 16-18 (Levi)
   Tutorial: Sun 14-15 | Mon 8-9 | Wed 12-13
   ```
   - `|` separates groups. A comma separates sessions of the same group.
   - The lecturer goes in brackets.
   - Days are Sun to Fri, or Hebrew: `א ב ג ד ה ו` or `ראשון`, `שני`…
4. **Add fixed commitments**, one per line: `Pilates: Sun 19-21, Wed 19-21`
5. **Set your preferences.** Results update as you type.
6. **Export** to your calendar, **Share** with a friend, or **Copy** as text.

## How it works

Everything runs in your browser, from one self-contained `index.html` file.
There's no server, no build step and no account.

```
 Text input ──► Parser ──► Solver ──► Scoring ──► Week view
 (courses,      (days,     (search     (penalty    (top 5, badges,
  commitments)   times,     every       points →    explanations)
                 groups)    combo)      0-100)
```

- **Parser.** Reads each line into course parts, groups and sessions. It understands
  English and Hebrew days and several time formats, and reports every line it could
  not fully read.
- **Solver.** Drops groups that break a hard rule: your start and finish hours, a fixed
  commitment, or a free day. Then it runs a depth-first search with backtracking,
  starting with the course parts that have the fewest options, and skips any
  group that clashes with one already picked. Safety cap: 400,000 steps.
- **Scoring.** Each schedule gets penalty points for gap hours, campus days, missed or
  avoided lecturers, and hours outside your preferred time of day. Lower is better.
  The best 5 are shown, with a 0-100 match score.
- **Explainer.** When nothing fits, it finds the blocked groups or the courses that
  always clash. It tests possible changes one by one and only suggests the ones
  that really produce a schedule.
- **Sharing.** The schedule is compressed with the browser's built-in compressor and
  placed after the `#` in the link. That part of a URL is never sent to a server.

**Privacy:** your data is saved only in your browser (`localStorage`).
Share links contain only what you choose to share.
After your first schedule, a one-time card asks "How useful was this? 1-5". If you answer, only the
rating and your optional comment go to the app's Google Form. No schedule, name or tracking data is sent.

## Research

Before building the agent, I tested whether LLMs can build a timetable on their own. [See the results](experiments/llm-only-scheduling/README.md).

## Roadmap

Next up, ranked with RICE scoring (full detail in **[ROADMAP.md](ROADMAP.md)**):

- [ ] Keep your selected option when you edit
- [ ] Clearer setup flow (no fake progress counter)
- [ ] Mobile day-by-day view
- [ ] "Why this score" explanation
- [ ] Back up and restore your data as a file
- [ ] Options that are truly different ("Friday free", "No 8am")

## For contributors

Read **[CLAUDE.md](CLAUDE.md)** first. The key rules:
1. Keep everything in **one** self-contained `index.html`.
2. The UI is in English, but parsing must keep accepting Hebrew.
3. Don't change the `window.claude` calls (AI assistant and mic on claude.ai).
4. Big changes start with a short plan.

To test locally, open `index.html` in a browser. To test share links, serve the folder:
`python3 -m http.server`, then open http://localhost:8000.

## License

No license has been chosen yet. <!-- TODO: add a LICENSE file (for example MIT) -->
