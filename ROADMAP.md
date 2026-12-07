# Roadmap

Last updated: December 2026.
This roadmap ranks the next features with **RICE** scoring, so we build what helps the most students
for the least effort.

## How we score

**RICE score = Reach × Impact × Confidence ÷ Effort**

| Factor | Meaning | Scale |
|---|---|---|
| **Reach** | Students affected per quarter | Number of students |
| **Impact** | How much it helps each of them | 3 = massive, 2 = high, 1 = medium, 0.5 = low, 0.25 = minimal |
| **Confidence** | How sure we are about the numbers | 100% = data, 80% = strong signal, 50% = educated guess |
| **Effort** | Work needed | Person-weeks |

> **Important: these are assumptions, not data.** The app has no usage analytics.
> Reach assumes a baseline of **1,000 active students per quarter**, with about **60% on mobile**.
> Inputs come from the first-time-user UX review (December 2026) and from testing.
> Replace them with real numbers once we can measure (see "Measure first" below).

## Ranked backlog

| Rank | Feature | Reach | Impact | Confidence | Effort | **RICE** |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Keep the selected option when you edit | 400 | 0.5 | 100% | 0.1 | **2,000** |
| 2 | Clearer setup flow | 1,000 | 0.5 | 80% | 0.5 | **800** |
| 3 | Mobile day-by-day view | 600 | 1 | 80% | 0.75 | **640** |
| 4 | "Why this score" explanation | 800 | 0.5 | 70% | 0.5 | **560** |
| 5 | Back up and restore data as a file | 300 | 1 | 70% | 0.5 | **420** |
| 6 | Mobile setup-first layout | 600 | 1 | 70% | 1 | **420** |
| 7 | Options that are truly different | 800 | 1 | 60% | 1.5 | **320** |
| 8 | Saturday and late-evening classes | 100 | 1 | 90% | 0.5 | **180** |
| 9 | Hebrew (RTL) interface *(parked)* | 600 | 1 | 70% | 3 | **140** |
| 10 | Simple course form (no text format) | 500 | 1 | 50% | 2 | **125** |
| 11 | Invite friends to a free slot (.ics) | 200 | 0.5 | 60% | 0.5 | **120** |
| 12 | Import from the university website (without AI) | 700 | 2 | 30% | 4 | **105** |
| 13 | Non-blocking solver, honest partial results | 100 | 1 | 80% | 1 | **80** |
| 14 | Accessibility: keyboard tabs, screen-reader list | 50 | 2 | 80% | 1 | **80** ⚑ |

⚑ = scheduled earlier than its score. See the note on item 14.

## Why each item scored this way

1. **Keep the selected option when you edit (2,000).** Today any edit jumps back to "Best match",
   even while you're comparing Option 3. It's a tiny fix and we're certain of it, which is why it's
   the top quick win. *(UX review #10)*
2. **Clearer setup flow (800).** The step counter shows "5 of 5" with ticks on steps you never
   touched, and a big "Find my best schedules" button competes with live results. Every user
   sees this, and it's cheap to fix. *(UX review #8)*
3. **Mobile day-by-day view (640).** On a phone, the 6-column grid shows only Sun to Tue. A
   swipeable day list fixes the biggest mobile pain for our largest group, at modest effort.
   *(UX review #5, part 1)*
4. **"Why this score" (560).** "68/100, Good schedule" means little without context. A short
   breakdown ("-12 for 3 gap hours") builds trust in the ranking. Low effort, broad reach.
   *(UX review #9, part 1)*
5. **Back up and restore (420).** Data lives in one browser only. Clearing it, or switching
   laptops, loses everything. A download-and-upload file is simple and stays inside the
   one-file rule. Reach is moderate: it mostly matters to returning users.
6. **Mobile setup-first layout (420).** On phones, the setup panel starts more than 2 screens
   down, so every edit needs a long scroll. Same reach as item 3, but more layout work and less
   certainty about the best pattern. *(UX review #5, part 2)*
7. **Options that are truly different (320).** Today the top 5 often differ only by one
   tutorial group. Real alternatives, labeled "Friday free" or "No 8am", add real value, but
   designing the diversity rule takes effort and needs testing. *(UX review #9, part 2)*
8. **Saturday and late-evening classes (180).** Cheap and well understood, but only some
   programs (evening and weekend tracks) need it, so reach is small.
9. **Hebrew (RTL) interface (140), parked.** Valuable for Israeli students, but it conflicts
   with the current project rule (English UI) and needs a full right-to-left layout pass.
   **This needs a product decision before it can be scheduled.**
10. **Simple course form (125).** Removes the text format for people who find it hard. Big
    effort, and we're unsure it beats the new live preview and flexible time formats. Revisit
    after we see whether input errors drop.
11. **Invite friends to a free slot (120).** A natural next step after "Free together": one click
    creates a calendar invite. Low effort, but only for students who use Compare.
12. **Import from the university website (105).** High impact if it works, but each university's
    site differs, the work is large and confidence is low. The AI import on claude.ai already
    covers part of this need.
13. **Non-blocking solver (80).** Large inputs freeze the page for about 0.8 seconds, and when the
    search hits its limit we should say "best of a partial search". It matters for power
    users only.
14. **Accessibility (80, ⚑ scheduled now).** RICE undervalues this: for a student who uses a
    keyboard or screen reader, the app is unusable today. It's the right thing to do, and many
    universities require it. We'll ship the quick parts (keyboard tabs, a text list of the
    schedule) in **Now**.

## Plan

| | Items | Goal |
|---|---|---|
| **Now** (next 2 to 4 weeks) | 1, 2, 3, 4, plus quick accessibility wins from 14 | Fix the most common friction, especially on mobile |
| **Next** (1 to 2 months) | 5, 6, 7, 8 | Retention and better choices |
| **Later** | 10, 11, 12, 13 | Bigger bets, after we have usage data |
| **Parked** | 9 | Needs a product decision on the UI language rule |

## Measure first

These are not features. They make the scores above real:

- **Validate on real surfaces.** Test the AI assistant on claude.ai, a real Google Calendar import,
  and share links on GitHub Pages and phones. These haven't been confirmed end to end yet.
- **Add a simple feedback link** ("Was this schedule useful? 👍 / 👎") to learn reach and impact
  without tracking anyone.
- **Re-score every quarter** with what we learn.

## Done (December 2026)

- Export to calendar (.ics), with semester dates
- "Why nothing fits" explainer, with Apply buttons and suggestions that are checked before they're shown
- Live input preview, flexible time formats, and a red warning for ignored lines
- "Start my own schedule", Undo for destructive actions, AI bar hidden off claude.ai
- Free days as a hard rule, with a "Nice to have" option
- Share links and "Compare with friends" with green "Free together" bands
- One-time "How useful was this? 1-5" feedback card, sent to a Google Form
- Parser test suite (20 cases, 100%), accessibility fixes (0 axe issues), compact mobile banner
