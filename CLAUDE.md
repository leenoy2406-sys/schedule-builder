# Schedule Builder: project context

A web app that builds the best weekly timetable for university students.
The student enters course groups, fixed commitments and preferences.
The app finds clash-free combinations, scores them and shows the top 5.
An AI assistant (text and voice) can fill in the inputs from a free-text message.

## Rules

1. **One file only.** Keep everything in ONE self-contained `index.html`.
   HTML, CSS and JS stay inline. No build step, no extra JS or CSS files, no npm packages.
   (Google Fonts via `<link>` is the only external resource today.)
2. **English UI, bilingual parsing.** All UI text is in English.
   Parsing must keep accepting Hebrew input too:
   - Hebrew day letters `א ב ג ד ה ו` (Sun to Fri) in the `SLOT` regex and `HEB` array.
   - Hebrew keywords in `KW` (icon guessing).
   - The Arabic/Hebrew comma `،` in `list()`.
   - The assistant prompt that says messages may be in English or Hebrew.
   Do not remove these when refactoring.
3. **Do NOT change or remove the `window.claude` calls.**
   - `window.claude.use('sample')`: the AI assistant, "Import text or screenshot", image upload.
   - `window.claude.use('dictation')`: the mic button.
   These only work when the app runs on claude.ai. Outside claude.ai they resolve to null
   and the app falls back gracefully (AI bar hidden with a tip, mic hidden). Keep that fallback.
4. **Plan first for big changes.** Before any big change (new feature, refactor,
   solver or scoring change, data format change), show a short plan and wait for the
   user's OK. Small fixes can go ahead.

## Architecture (all inside the single `<script>` block)

### 1. Input parsing
- `SLOT` regex finds sessions: a day (English, Hebrew name like `שני`, or Hebrew letter like `ב`)
  plus a time range. `times()` reads 10-12, 10:30-12, 10.30-12, 4pm-6pm, 4-6pm, `9 to 11`, `9 עד 11`.
  Bare 1-6 means afternoon (4-6 = 16:00-18:00). `slots()` returns `{d, s, e}` (day 0=Sun..5=Fri, minutes).
- `parseCourses(text)`: a line without `:` is a course name. A line with `:` is a component
  (Lecture, Tutorial...). Groups are split by `|`, sessions by `,`, lecturer in `( )`.
  Returns `{courses, errs, lines}`. `lines` drives the live "What I understood" preview
  (`previewHTML`) and the red "N lines ignored" banner. `dayCount` flags "Sun, Tue 10-12" (day with no time).
- `SLOT_R` reads time-before-day (`10-12 Mon`, `10-12 יום ב`) when `SLOT` finds nothing. `unbullet()` strips
  leading bullets. A colon with no digits after it is part of a course name (`Physics: Mechanics`).
  A reversed range is read as pm only if it then lasts 9 hours or less (`9-5` = 9-17; `12-10` is an error).
- `parseFixed(text)`: `Name: Day H-H, Day H-H`, one commitment per line. Without a colon, the text before
  the first session is the name (`Gym Mon 18-20`, found by `firstSlotAt()`).
- `prefs()`: reads the Preferences step (morning/late/any, few days, no gaps,
  min start, max end, liked and avoided lecturers). Free days live in the `free` Set.

### 2. Solver (`solve()`, `buildComps()`, `search()`, `explain()`)
- `buildComps()` makes one "component" per course part. `groupWhy()` lists what blocks each group.
  Hard rules: start/finish window, fixed commitments, free days (unless "Nice to have" is ticked).
- `search()` sorts components by fewest options, then runs a depth-first search with backtracking.
  Cap: 400,000 nodes in `solve()`. Keeps the top 5 by penalty, or stops at the first fit (`firstOnly`).
- No result: `explain()` gives plain-words reasons (blocked groups, or course pairs that always clash)
  and up to 3 suggestions, each re-checked with `fits()`. Time and free-day suggestions have Apply buttons;
  fixed commitments and courses are only suggested, never edited.

### 3. Scoring (`score()`, `scoreOf()`, `BADGES`)
- Penalty-based: lower is better. Inputs: gap minutes, number of campus days,
  sessions on wanted-free days, missed or avoided lecturers, hours after 14:00
  (morning pref) or before 10:00 (late pref). Weights grow when a preference is checked.
- `noBreak`: days with 2+ classes, 5h+ from the first start to the last end, and no gap of 30 minutes
  or more. Each such day adds 3 to the penalty and shows a "long day with no 30-minute break" pill.
  Only classes count (fixed commitments do not), like `gaps`.
- `scoreOf()` maps penalty to a 5..100 "match" score for the ring.
- `BADGES` are pass/fail checks (Zero gaps, Long weekend, etc.). A newly earned badge
  triggers a toast and confetti (`celebrate()`).

### 4. Rendering (`render()`)
- Tabs for Best match + options, the score board with ring and badges,
  a 6-day week grid with absolutely positioned blocks (56px per hour),
  "why" pills that explain the result, and a legend of chosen groups.
- Colors and icons per item come from `style()`: user override in `S.styles`,
  else palette color by index and an icon guessed from the name.
- Themes (`THEMES`), fonts (`FONTS`) and dark mode set CSS variables on `:root`.

### State and persistence
- `S` holds current state. `snapshot()` / `load()` / `save()` sync with
  `localStorage` key `schedule-builder-v3-en` (dark mode: `...-dark`).
- Any input change calls `go()` (250ms debounce) which re-solves and saves.
- Starts with `SAMPLE` data (`isSample`). "Start my own schedule" clears it. "Start over" and
  "Load example" replace data with a 7-second Undo toast (`replaceAll`, `undoToast`).
- Off claude.ai, `body.noai` hides the AI bar and shows a short tip instead.

### Share and compare
- Share link = page address + `#s=<code>`. Code: `z` + base64url(deflate-raw(JSON)), or `j` + base64url(JSON)
  on old browsers. JSON v1: `{v:1, n?, p:[[course,type,lecturer,[[d,s,e]...]]...], f?:[[name,[[d,s,e]...]]...]}`.
  The `#` part never reaches a server. Keep v1 links readable if the format changes (bump `v`).
- `SHARE_BASE` (GitHub Pages) is used when the page has no shareable address (claude.ai, file://).
- Every link is untrusted input: `cleanShare()` validates and trims it. Always escape its text.
- Opening a link shows a read-only view (`viewing`, `renderView()`); it never touches the student's own data.
- "Compare with friends": up to 3 friends, saved in `localStorage` key `...-friends`.
  `freeTogether()` finds common free slots inside the student's start/finish hours; `weekGrid()` draws
  friends' busy time (hatched) and green "Free together" bands.

### Feedback card
- `#fbBox`, shown once (localStorage `...-fb`) after the first real schedule; never on the sample,
  a shared view or an error. `FEEDBACK` holds the Google Form URL and entry IDs. With entry IDs set,
  the rating is POSTed in the background (`no-cors`); without them, the form opens in a new tab.
  Only the rating and the optional comment are sent.

### AI assistant (claude.ai only)
- Chat bar sends the current state plus the message to `sample(...)` and expects JSON
  `{courses, fixed, prefs, reply}`. `FORMAT` describes the text format to the model.
- Paste/screenshot import converts university timetable text or an image into the
  COURSES format.
- Dictation streams partial text into the input and auto-submits when recording stops.

### Accessibility (keep it)
- Text on the brand color uses `--on-brand`, set in `applyLook()` with `ink()`. Never hard-code `#fff` there.
- Light `--soft` is `#6d6a75` (4.5:1 contrast). Tabs use roving tabindex with arrow keys; accordion
  buttons carry `aria-expanded`; `#toastBox` is a polite live region; scroll areas have `tabindex="0"`.

## Tests (dev tooling, not part of the app)
- `node tests/parser.test.js`: 21 English, Hebrew and messy-format parser cases. Needs Playwright.
  Run it after any parser change. Current result: 21/21.
- Lecture and tutorial registered together go in ONE component line, a name after each session:
  `Lecture+Tutorial: Mon 10-13 (Cohen), Mon 14-15 (Dana)`. The step 1 hint and `FORMAT` teach this.
- A group can have several names in brackets (lecturer and tutor). `lect` keeps all of them,
  joined with `, ` (case 21). Lecturer preferences match by `includes`, so each name still counts.
