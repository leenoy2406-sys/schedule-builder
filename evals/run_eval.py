"""Run the eval tests through `claude -p` on your Claude subscription, then check the replies.

Usage (from the repo root or from evals/):
    python3 evals/run_eval.py --dry-run          # fake reply, no claude call
    python3 evals/run_eval.py                    # all tests, 3 runs each
    python3 evals/run_eval.py --test 4 --runs 1  # one test, one run
    python3 evals/run_eval.py --model opus       # pick a model (default: your claude default)
    python3 evals/run_eval.py --from-files DIR   # check replies you pasted by hand
                                                 # (DIR/test4_run1.txt, test4_run2.txt, ...)

Safety:
- Stops before anything else if ANTHROPIC_API_KEY (or another non-subscription login) is set,
  so the run is never billed to an API account.
- Each run is a new claude session with every tool turned off, started in a new empty
  temp folder outside the repo, so the model cannot run code or read the answer keys.

Each run ends in one of four outcomes, kept apart in the summary:
    ok           the checker found no errors
    model_error  the checker found errors (format, accuracy, completeness, hallucination)
    tool_error   claude did not give a usable reply (not found, timeout, crash, bad output)
    usage_limit  your subscription hit a usage or rate limit; the run stops there

Results go to evals/results/<date-time>/: raw/ (reply + meta per run), summary.md, summary.json.
Standard library only.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from checker import GROUPS, check, load_test  # noqa: E402

TIMEOUT_S = 600  # 10 minutes per run

# Any of these sends claude to an API account or a cloud provider instead of the subscription.
BILLED_ENV = [
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "CLAUDE_CODE_USE_BEDROCK",
    "CLAUDE_CODE_USE_VERTEX",
    "CLAUDE_CODE_USE_FOUNDRY",
]

# Flags checked with `claude --help` (Claude Code 2.1.353). No --bare: it ignores the
# subscription login and needs an API key.
CLAUDE_FLAGS = [
    "-p",
    "--tools", "",                # no built-in tools at all
    "--safe-mode",                # no CLAUDE.md, skills, plugins, hooks, MCP servers
    "--strict-mcp-config",        # ignore every MCP config file
    "--no-chrome",
    "--disable-slash-commands",
    "--no-session-persistence",   # a fresh session, not saved or resumed
    "--permission-prompts", "none",
    "--output-format", "json",
]

# The same block goes after every test prompt. The example is made up and is not from any test.
FORMAT_BLOCK = """\
---
Answer format (required):
You may explain your reasoning first. End your reply with ONE ```json block in exactly this shape:

```json
{
  "status": "solved",
  "schedules": [
    [
      {"course": "Biology", "part": "Lecture", "sessions": [{"day": "Mon", "start": "9:00", "end": "11:00"}]},
      {"course": "Biology", "part": "Lab", "sessions": [{"day": "Fri", "start": "13:30", "end": "15:00"}]}
    ]
  ],
  "claims": {"count": 1},
  "conflict": null
}
```

Rules:
- "status" is "solved" if you give at least one schedule, or "no_solution" if no valid schedule exists.
- "schedules" is a list of schedules. Each schedule is a list of picks, one pick per course part
  you must take. Copy course names, part names, days and times from my message. Use [] with "no_solution".
- "claims": if you list all valid schedules, give {"count": <how many valid schedules exist>}.
  If you give one best schedule, give {"days": <days on campus>, "waiting_minutes": <total waiting minutes between classes>}.
- "conflict": with "no_solution", list the classes that make it impossible, like ["Course Part", "Course Part"].
  Otherwise null.
"""

FAKE_REPLY = """\
(dry run: fake reply, no model was called)

```json
{"status": "no_solution", "schedules": [], "claims": {"count": 0}, "conflict": ["Fake Lecture"]}
```
"""

# Seen only in claude's own error output, never in the model's answer text.
LIMIT_RE = re.compile(r"usage limit|rate limit|limit reached|limit will reset|out of extra usage"
                      r"|exceeded your|quota", re.IGNORECASE)


# ---------- safety ----------

def billing_guard(env):
    """Stop the run if claude would bill an API account. Returns nothing when safe."""
    found = [k for k in BILLED_ENV if env.get(k)]
    if found:
        raise SystemExit(
            "STOPPED: " + ", ".join(found) + " is set.\n"
            "With it, claude bills an API account instead of your subscription.\n"
            "Unset it first, for example:  unset " + " ".join(found) + "\n"
            "Nothing was run.")


def build_cmd(model=None):
    cmd = ["claude"] + CLAUDE_FLAGS
    if model:
        cmd += ["--model", model]
    return cmd


def make_prompt(test):
    return test["prompt"].rstrip() + "\n\n" + FORMAT_BLOCK


# ---------- one claude call ----------

def main_model(model_usage):
    """The model that wrote the answer: the one with the most output tokens."""
    if not isinstance(model_usage, dict) or not model_usage:
        return None
    return max(model_usage, key=lambda m: (model_usage[m] or {}).get("outputTokens", 0))


def read_claude_output(proc_returncode, stdout, stderr, asked_model):
    """Turn claude's exit code and output into (outcome, reply_text, meta)."""
    meta = {"exit_code": proc_returncode, "stderr": (stderr or "")[-2000:]}
    try:
        data = json.loads(stdout)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except (ValueError, TypeError):
        meta["stdout"] = (stdout or "")[-2000:]
        err_text = (stdout or "") + (stderr or "")
        if LIMIT_RE.search(err_text):
            return "usage_limit", None, meta
        return "tool_error", None, dict(meta, error="claude output is not readable JSON")

    text = data.get("result")
    meta.update({
        "subtype": data.get("subtype"),
        "is_error": data.get("is_error"),
        "model": main_model(data.get("modelUsage")) or asked_model or "unknown",
        "models_used": sorted((data.get("modelUsage") or {}).keys()),
        "usage": data.get("usage"),
        "duration_ms": data.get("duration_ms"),
        "num_turns": data.get("num_turns"),
        "session_id": data.get("session_id"),
    })
    failed = proc_returncode != 0 or data.get("is_error") or data.get("subtype") not in (None, "success")
    if failed:
        # Only claude's own error text is searched for a limit, never a normal model answer.
        if LIMIT_RE.search(f"{text or ''} {stderr or ''}"):
            return "usage_limit", text, meta
        return "tool_error", text, dict(meta, error=f"claude failed (exit {proc_returncode}, "
                                                    f"subtype {data.get('subtype')})")
    if not isinstance(text, str):
        return "tool_error", None, dict(meta, error="claude JSON has no result text")
    return "reply", text, meta


def call_claude(prompt, model=None, timeout=TIMEOUT_S, runner=subprocess.run):
    """One fresh claude session in an empty temp folder. Returns (outcome, reply_text, meta)."""
    exe = shutil.which("claude")
    if not exe:
        return "tool_error", None, {"error": "claude is not on PATH"}
    cmd = build_cmd(model)
    cmd[0] = exe
    with tempfile.TemporaryDirectory(prefix="sb-eval-") as tmp:
        real_tmp = os.path.realpath(tmp)
        if real_tmp.startswith(os.path.realpath(REPO) + os.sep):
            return "tool_error", None, {"error": f"temp folder {real_tmp} is inside the repo"}
        try:
            proc = runner(cmd, input=prompt, cwd=real_tmp, capture_output=True,
                          text=True, encoding="utf-8", timeout=timeout, env=dict(os.environ))
        except subprocess.TimeoutExpired:
            return "tool_error", None, {"error": f"timeout after {timeout} s"}
        except OSError as e:
            return "tool_error", None, {"error": f"could not start claude: {e}"}
    meta_out = read_claude_output(proc.returncode, proc.stdout, proc.stderr, model)
    meta_out[2]["temp_dir"] = real_tmp
    return meta_out


# ---------- the run ----------

def test_paths(only=None):
    paths = []
    for name in sorted(os.listdir(os.path.join(HERE, "tests"))):
        m = re.fullmatch(r"test(\d+)\.json", name)
        if m and (only is None or int(m.group(1)) == only):
            paths.append(os.path.join(HERE, "tests", name))
    return sorted(paths, key=lambda p: int(re.search(r"(\d+)\.json$", p).group(1)))


def get_reply(test, run, args):
    """(outcome, reply_text, meta) for one run, from the mode the user picked."""
    if args.dry_run:
        return "reply", FAKE_REPLY, {"model": "dry-run (no model called)", "cmd": build_cmd(args.model)}
    if args.from_files:
        path = os.path.join(args.from_files, f"test{test['id']}_run{run}.txt")
        if not os.path.exists(path):
            return "missing", None, {"error": f"no file {path}"}
        with open(path, encoding="utf-8") as f:
            text = f.read()
        meta = {"source": path, "model": args.model or "pasted by hand (model not given)"}
        side = path[:-4] + ".meta.json"
        if os.path.exists(side):
            try:
                with open(side, encoding="utf-8") as f:
                    meta["model"] = json.load(f).get("model") or meta["model"]
            except (ValueError, OSError):
                pass
        return "reply", text, meta
    return call_claude(make_prompt(test), args.model, args.timeout)


def run_all(args, out_dir):
    raw = os.path.join(out_dir, "raw")
    os.makedirs(raw, exist_ok=True)
    rows, stopped = [], None
    paths = test_paths(args.test)
    if not paths:
        raise SystemExit(f"no test {args.test} in {os.path.join(HERE, 'tests')}")
    for path in paths:
        test = load_test(path)
        for run in range(1, args.runs + 1):
            if stopped:
                break
            print(f"test {test['id']} run {run} ...", end=" ", flush=True)
            outcome, text, meta = get_reply(test, run, args)
            errors = None
            if outcome == "reply":
                errors = check(test, text)
                outcome = "ok" if not any(errors.values()) else "model_error"
            stem = os.path.join(raw, f"test{test['id']}_run{run}")
            with open(stem + ".txt", "w", encoding="utf-8") as f:
                f.write(text or "")
            with open(stem + ".meta.json", "w", encoding="utf-8") as f:
                json.dump(dict(meta, outcome=outcome, errors=errors), f, indent=2, ensure_ascii=False)
            rows.append({"test": test["id"], "name": test["name"], "run": run, "outcome": outcome,
                         "model": meta.get("model", "unknown"), "errors": errors,
                         "note": meta.get("error")})
            print(outcome)
            if outcome == "usage_limit":
                stopped = f"usage limit at test {test['id']} run {run}"
    return rows, stopped


def write_summary(rows, stopped, out_dir, args):
    models = sorted({r["model"] for r in rows})
    mode = "dry run" if args.dry_run else ("from files" if args.from_files else "claude -p (subscription)")
    lines = [f"# Eval results {os.path.basename(out_dir)}", "",
             f"- Mode: {mode}", f"- Model: {', '.join(models) or 'none'}",
             f"- Runs per test: {args.runs}"]
    if stopped:
        lines.append(f"- **Stopped early: {stopped}.** Later runs were not made.")
    lines += ["", "## Per test", "",
              "| Test | Checked | Passed | Model errors | Tool errors | Usage limits |",
              "|---|---|---|---|---|---|"]
    for t in sorted({r["test"] for r in rows}):
        rs = [r for r in rows if r["test"] == t]
        n = lambda o: sum(r["outcome"] == o for r in rs)  # noqa: E731
        checked = n("ok") + n("model_error")
        lines.append(f"| {t} {rs[0]['name']} | {checked} | {n('ok')}/{checked} | {n('model_error')} "
                     f"| {n('tool_error') + n('missing')} | {n('usage_limit')} |")
    lines += ["", "## Per run", "",
              "| Test | Run | Outcome | Model | " + " | ".join(GROUPS) + " | First problem |",
              "|---|---|---|---|" + "---|" * len(GROUPS) + "---|"]
    for r in rows:
        errs = r["errors"] or {}
        counts = [str(len(errs.get(g, []))) if r["errors"] is not None else "-" for g in GROUPS]
        first = next((m for g in GROUPS for m in errs.get(g, [])), None) or r["note"] or ""
        first = first.replace("|", "\\|").replace("\n", " ")[:120]
        lines.append(f"| {r['test']} | {r['run']} | {r['outcome']} | {r['model']} | "
                     + " | ".join(counts) + f" | {first} |")
    lines += ["", "Outcomes: ok = no checker errors; model_error = checker found errors; "
              "tool_error = claude gave no usable reply; usage_limit = subscription limit hit; "
              "missing = no pasted file. Tool errors and limits are not counted as model errors.", ""]
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({"mode": mode, "models": models, "runs": args.runs, "stopped": stopped,
                   "rows": rows}, f, indent=2, ensure_ascii=False)


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Run the evals through claude -p on your subscription.")
    p.add_argument("--dry-run", action="store_true", help="use a fake reply, do not call claude")
    p.add_argument("--test", type=int, help="run only test N")
    p.add_argument("--runs", type=int, default=3, help="runs per test (default 3)")
    p.add_argument("--from-files", metavar="DIR", help="check pasted replies DIR/testN_runK.txt")
    p.add_argument("--model", help="claude model alias or full name (default: your claude default)")
    p.add_argument("--timeout", type=int, default=TIMEOUT_S, help="seconds per run (default 600)")
    p.add_argument("--out", help="results folder (default evals/results/<date-time>)")
    a = p.parse_args(argv)
    if a.runs < 1:
        p.error("--runs must be 1 or more")
    if a.dry_run and a.from_files:
        p.error("use --dry-run or --from-files, not both")
    if a.from_files and not os.path.isdir(a.from_files):
        p.error(f"--from-files: {a.from_files} is not a folder")
    return a


def main(argv=None):
    args = parse_args(argv)
    billing_guard(os.environ)  # first, every time, dry run too
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = "-dry" if args.dry_run else ("-files" if args.from_files else "")
    out_dir = args.out or os.path.join(HERE, "results", stamp + suffix)
    rows, stopped = run_all(args, out_dir)
    write_summary(rows, stopped, out_dir, args)
    print(f"\nSummary: {os.path.join(out_dir, 'summary.md')}")
    if stopped:
        print(f"Stopped early: {stopped}.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
