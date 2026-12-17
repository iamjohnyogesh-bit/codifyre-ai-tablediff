"""Tests for the command line interface."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from tablediff.cli import main

OLD = "id,name\n1,Ada\n2,Grace\n"
NEW = "id,name\n1,Ada\n2,Grace Hopper\n"


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.path.join(self.tmp.name, "old.csv")
        self.new = os.path.join(self.tmp.name, "new.csv")
        self.same = os.path.join(self.tmp.name, "same.csv")
        for path, text in ((self.old, OLD), (self.new, NEW), (self.same, OLD)):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_text_success(self):
        code, out, err = self.run_cli(self.old, self.new, "--key", "id")
        self.assertEqual(code, 0)
        self.assertIn("changed:", out)
        self.assertIn("Grace -> Grace Hopper", out)
        self.assertEqual(err, "")

    def test_fail_on_changes(self):
        code, _, _ = self.run_cli(self.old, self.new, "--key", "id", "--fail-on-changes")
        self.assertEqual(code, 1)

    def test_fail_on_changes_when_equal(self):
        code, _, _ = self.run_cli(self.old, self.same, "--key", "id", "--fail-on-changes")
        self.assertEqual(code, 0)

    def test_json_format(self):
        code, out, _ = self.run_cli(self.old, self.new, "--key", "id", "--format", "json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["counts"]["changed"], 1)

    def test_markdown_format(self):
        code, out, _ = self.run_cli(self.old, self.new, "--key", "id", "--format", "markdown")
        self.assertEqual(code, 0)
        self.assertIn("# tablediff", out)

    def test_html_output(self):
        target = os.path.join(self.tmp.name, "report.html")
        code, out, err = self.run_cli(self.old, self.new, "--key", "id", "--html", target)
        self.assertEqual(code, 0)
        self.assertIn("wrote", err)
        with open(target, encoding="utf-8") as handle:
            page = handle.read()
        self.assertIn("Codifyre AI", page)
        self.assertIn("Table diff", page)

    def test_quiet(self):
        code, out, _ = self.run_cli(self.old, self.new, "--key", "id", "--quiet")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")

    def test_missing_key_flag(self):
        with self.assertRaises(SystemExit) as caught:
            self.run_cli(self.old, self.new)
        self.assertEqual(caught.exception.code, 2)

    def test_bad_input_exits_2(self):
        code, out, err = self.run_cli(self.old, os.path.join(self.tmp.name, "nope.csv"), "--key", "id")
        self.assertEqual(code, 2)
        self.assertIn("file not found", err)
        self.assertEqual(out, "")

    def test_negative_tolerance(self):
        code, _, err = self.run_cli(self.old, self.new, "--key", "id", "--tolerance", "-1")
        self.assertEqual(code, 2)
        self.assertIn("cannot be negative", err)

    def test_negative_limit(self):
        code, _, err = self.run_cli(self.old, self.new, "--key", "id", "--limit", "-1")
        self.assertEqual(code, 2)
        self.assertIn("cannot be negative", err)

    def test_unwritable_html_target(self):
        code, _, err = self.run_cli(self.old, self.new, "--key", "id", "--html", "/nope/x/report.html")
        self.assertEqual(code, 2)
        self.assertIn("cannot write", err)


if __name__ == "__main__":
    unittest.main()
