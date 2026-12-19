"""Tests for run_eval.py. Run: python3 test_run_eval.py   (no claude call is made)"""
import json
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import run_eval
from checker import load_test

HERE = os.path.dirname(os.path.abspath(__file__))


def out(result="ok", is_error=False, subtype="success", model="claude-opus-5-5"):
    return json.dumps({"type": "result", "subtype": subtype, "is_error": is_error, "result": result,
                       "modelUsage": {model: {"outputTokens": 50}, "claude-haiku-5-5": {"outputTokens": 3}},
                       "usage": {"input_tokens": 10, "output_tokens": 50}})


class Guard(unittest.TestCase):
    def test_each_billed_var_stops(self):
        for k in run_eval.BILLED_ENV:
            with self.assertRaises(SystemExit) as e:
                run_eval.billing_guard({k: "x"})
            self.assertIn(k, str(e.exception))

    def test_clean_env_passes(self):
        run_eval.billing_guard({"PATH": "/bin", "ANTHROPIC_API_KEY": ""})

    def test_main_stops_before_running(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test"}), \
             mock.patch.object(run_eval, "run_all") as ra:
            with self.assertRaises(SystemExit):
                run_eval.main(["--dry-run"])
            ra.assert_not_called()


class Command(unittest.TestCase):
    def test_all_tools_off_and_fresh_session(self):
        cmd = run_eval.build_cmd()
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        for flag in ("-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        self.assertNotIn("--bare", cmd)
        self.assertEqual(run_eval.build_cmd("opus")[-2:], ["--model", "opus"])

    def test_runs_in_empty_temp_folder_outside_repo(self):
        seen = {}

        def fake(cmd, cwd, input, **kw):
            seen["cwd"], seen["files"], seen["input"] = cwd, os.listdir(cwd), input
            return subprocess.CompletedProcess(cmd, 0, out(), "")
        with mock.patch("shutil.which", return_value="/usr/bin/claude"):
            outcome, text, meta = run_eval.call_claude("hello", runner=fake)
        self.assertEqual(outcome, "reply")
        self.assertEqual(seen["files"], [])
        self.assertFalse(seen["cwd"].startswith(os.path.realpath(run_eval.REPO)))
        self.assertFalse(os.path.exists(seen["cwd"]))  # deleted after the run
        self.assertEqual(seen["input"], "hello")

    def test_prompt_has_format_block_and_no_answer(self):
        for n in range(1, 6):
            t = load_test(os.path.join(HERE, "tests", f"test{n}.json"))
            p = run_eval.make_prompt(t)
            self.assertTrue(p.endswith(run_eval.FORMAT_BLOCK))
            for c in t["courses"]:
                self.assertNotIn(c["name"], run_eval.FORMAT_BLOCK)
            self.assertNotIn("expected_conflict", p)


class Outcomes(unittest.TestCase):
    def test_good_reply_and_model_name(self):
        o, text, meta = run_eval.read_claude_output(0, out("hi"), "", None)
        self.assertEqual((o, text, meta["model"]), ("reply", "hi", "claude-opus-5-5"))

    def test_usage_limit_is_its_own_outcome(self):
        o, _, _ = run_eval.read_claude_output(1, out("Claude usage limit reached. Resets 5pm",
                                                        is_error=True), "", None)
        self.assertEqual(o, "usage_limit")
        o, _, _ = run_eval.read_claude_output(1, "", "Error: rate limit exceeded", None)
        self.assertEqual(o, "usage_limit")

    def test_model_saying_limit_is_not_a_tool_problem(self):
        o, _, _ = run_eval.read_claude_output(0, out("There is no time limit reached here, quota fine"), "", None)
        self.assertEqual(o, "reply")

    def test_tool_errors(self):
        for args in [(1, out("boom", is_error=True), ""), (0, "not json", ""),
                     (0, out(subtype="error_max_turns"), ""), (0, json.dumps({"result": None}), "")]:
            self.assertEqual(run_eval.read_claude_output(*args, None)[0], "tool_error", args)

    def test_timeout_and_missing_claude(self):
        def slow(cmd, **kw):
            raise subprocess.TimeoutExpired(cmd, 1)
        with mock.patch("shutil.which", return_value="/usr/bin/claude"):
            self.assertEqual(run_eval.call_claude("x", runner=slow)[0], "tool_error")
        with mock.patch("shutil.which", return_value=None):
            self.assertEqual(run_eval.call_claude("x")[0], "tool_error")


class EndToEnd(unittest.TestCase):
    def run_main(self, *argv):
        tmp = tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {}, clear=False):
            for k in run_eval.BILLED_ENV:
                os.environ.pop(k, None)
            code = run_eval.main(list(argv) + ["--out", tmp])
        with open(os.path.join(tmp, "summary.json")) as f:
            return code, tmp, json.load(f)

    def test_dry_run_never_calls_claude(self):
        with mock.patch.object(run_eval, "call_claude") as cc:
            code, tmp, s = self.run_main("--dry-run", "--test", "2", "--runs", "2")
        cc.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual([(r["test"], r["run"]) for r in s["rows"]], [(2, 1), (2, 2)])
        self.assertTrue(os.path.exists(os.path.join(tmp, "raw", "test2_run2.txt")))
        self.assertTrue(os.path.exists(os.path.join(tmp, "summary.md")))

    def test_from_files_checks_pasted_replies(self):
        src = tempfile.mkdtemp()
        reply = ('```json\n{"status": "no_solution", "schedules": [], "claims": {"count": 0}, '
                 '"conflict": ["Simulation Tutorial", "Human Factors Lecture"]}\n```')
        with open(os.path.join(src, "test2_run1.txt"), "w") as f:
            f.write(reply)
        code, _, s = self.run_main("--from-files", src, "--test", "2", "--runs", "2")
        self.assertEqual([r["outcome"] for r in s["rows"]], ["ok", "missing"])

    def test_usage_limit_stops_the_run(self):
        with mock.patch.object(run_eval, "call_claude", return_value=("usage_limit", None, {})):
            code, _, s = self.run_main("--test", "1", "--runs", "3")
        self.assertEqual(code, 2)
        self.assertEqual(len(s["rows"]), 1)
        self.assertIn("usage limit", s["stopped"])


if __name__ == "__main__":
    unittest.main()
