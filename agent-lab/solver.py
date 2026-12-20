"""Runs the app's own solver. The JavaScript is read from ../index.html, so there is no second copy of the rules."""
import atexit
import json
import re
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

from py_mini_racer import MiniRacer

from clash import minutes

APP = Path(__file__).resolve().parent.parent / "index.html"
DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri")

# Everything from the first line of the app's script up to solve(), which is where the page itself takes over.
CORE = re.compile(r"<script>\s*\{\s*(const DAYS=.*?)^let inputErrs=", re.S | re.M)
SCORE_OF = re.compile(r"^const scoreOf=.*$", re.M)
# The penalty for a long day with no 30-minute break. Only the copy in memory is changed, so ignore_breaks can turn it off.
BREAK_PENALTY = re.compile(r"\+noBreak\*([\d.]+)")

# Same steps as solve() in the app, but it returns data instead of drawing the page.
RUN = """
return (courses,fixed,P)=>{
  const C=parseCourses(courses),F=parseFixed(fixed);
  P.free=new Set(P.free);free=P.free;
  const out={courseErrs:C.errs,fixedErrs:F.errs,schedules:[],found:0,capped:false,why:''};
  const comps=buildComps(C,F,P);
  if(!comps.length)return {...out,empty:true};
  if(comps.every(c=>c.opts.length)){
    const r=search(comps,P,400000,false);out.found=r.found;out.capped=r.capped;
    if(r.top.length||r.capped)return {...out,schedules:r.top.map(t=>({
      match_score:scoreOf(t),campus_days:t.sc.days,gap_hours:+(t.sc.gaps/60).toFixed(1),
      classes_on_wanted_free_days:t.sc.blocked,
      classes:t.pick.sort((a,b)=>a.ci-b.ci).map(p=>({course:p.course,part:p.type,group:p.gi+1,groups_available:p.total,
        lecturer:p.lect,sessions:p.slots.map(slotTxt)}))}))};
  }
  return {...out,why:explain(C,F,P,comps,comps.filter(c=>!c.opts.length))};
}
"""


@lru_cache(maxsize=1)
def engine():
    """Load the app's solver once."""
    page = APP.read_text(encoding="utf-8")
    core, score_of = CORE.search(page), SCORE_OF.search(page)
    if not core or not score_of:
        raise RuntimeError("could not find the solver in index.html, so agent-lab/solver.py needs an update")
    code, changed = BREAK_PENALTY.subn(r"+noBreak*(P.ignoreBreaks?0:\1)", core[1])
    if changed != 1:
        raise RuntimeError("could not find the break penalty in index.html, so agent-lab/solver.py needs an update")
    js = MiniRacer()
    atexit.register(js.close)  # without this, Python can hang on exit
    js.eval("const run=(()=>{" + code + score_of[0] + RUN + "})();0")
    return js


class Explanation(HTMLParser):
    """The app explains "no schedule" as HTML. This keeps the list items as plain text."""

    def __init__(self, html):
        super().__init__()
        self.lists, self.heading, self.in_heading, self.skip = {}, "", False, False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "h4":
            self.heading, self.in_heading = "", True
        elif tag == "li":
            self.lists.setdefault(self.heading, []).append("")
        elif tag == "button":
            self.skip = True

    def handle_endtag(self, tag):
        if tag == "h4":
            self.in_heading = False
        elif tag == "button":
            self.skip = False

    def handle_data(self, data):
        if self.in_heading:
            self.heading += data
        elif not self.skip and self.lists.get(self.heading):
            self.lists[self.heading][-1] += data

    def items(self, heading):
        return [text.strip() for text in self.lists.get(heading, [])]


def saturday_lines(text):
    """The app has no Saturday and can skip it without a warning, so it is reported here."""
    return [f"Line {n}: Saturday is not supported, so that time was ignored"
            for n, line in enumerate(text.splitlines(), 1)
            if re.search(r"(?:\bsat(?:urday)?\b|שבת)\.?\s*\d", line, re.I)]


def build_schedule(courses, fixed="", earliest_start="7:00", latest_end="22:00", free_days=(),
                   free_days_flexible=False, time_of_day="any", fewer_days=False, no_gaps=False,
                   preferred_lecturers=(), avoided_lecturers=(), ignore_breaks=False):
    """Return the app's best schedules, or its reasons when nothing fits."""
    start, end = minutes(earliest_start), minutes(latest_end)
    if start >= end:
        raise ValueError("earliest_start must be before latest_end")
    for day in free_days:
        if day not in DAYS:
            raise ValueError(f"not a valid free day: {day}")
    if time_of_day not in ("any", "morning", "late"):
        raise ValueError(f"not a valid time_of_day: {time_of_day}")

    prefs = {"pref": time_of_day, "fewDays": fewer_days, "noGaps": no_gaps, "minS": start, "maxE": end,
             "like": [x.strip() for x in preferred_lecturers if x.strip()],
             "avoid": [x.strip() for x in avoided_lecturers if x.strip()],
             "free": [DAYS.index(day) for day in free_days], "freeSoft": free_days_flexible,
             "ignoreBreaks": ignore_breaks}
    args = ",".join(json.dumps(x) for x in (courses, fixed, prefs))
    out = json.loads(engine().eval(f"JSON.stringify(run({args}))"))

    problems = ([f"courses, {e}" for e in out["courseErrs"] + saturday_lines(courses)]
                + [f"fixed, {e}" for e in out["fixedErrs"] + saturday_lines(fixed)])
    if out.get("empty"):
        raise ValueError("; ".join(["no courses could be read"] + problems))
    why = Explanation(out["why"])
    return {"found": bool(out["schedules"]), "schedules": out["schedules"],
            "combinations_found": out["found"], "search_complete": not out["capped"],
            "input_problems": problems,
            "reasons": why.items("Why"), "suggestions": why.items("What you can change")}
