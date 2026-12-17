"""Tests for the text, JSON, markdown and HTML reports."""

import datetime as dt
import json
import os
import tempfile
import unittest

from tablediff.diff import diff
from tablediff.report import build_html, render_json, render_markdown, render_text

OLD = "id,name,plan\n1,Ada,pro\n2,Grace,pro\n3,Alan,starter\n"
NEW = "id,name,plan\n1,Ada,pro\n2,Grace,team\n4,<script>alert(1)</script>,team\n"


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.path.join(self.tmp.name, "old.csv")
        new = os.path.join(self.tmp.name, "new.csv")
        with open(old, "w", encoding="utf-8") as handle:
            handle.write(OLD)
        with open(new, "w", encoding="utf-8") as handle:
            handle.write(NEW)
        self.result = diff(old, new, ["id"])

    def test_text_report(self):
        text = render_text(self.result)
        self.assertIn("tablediff", text)
        self.assertIn("+ 1 added", text)
        self.assertIn("~ 1 changed (1 cells)", text)
        self.assertIn("plan: pro -> team", text)

    def test_text_limit(self):
        text = render_text(self.result, limit=0)
        self.assertNotIn("more", text)

    def test_text_no_changes(self):
        old = os.path.join(self.tmp.name, "old.csv")
        unchanged = diff(old, old, ["id"])
        self.assertIn("no changes", render_text(unchanged))

    def test_json_report(self):
        payload = json.loads(render_json(self.result))
        self.assertEqual(payload["tool"], "tablediff")
        self.assertEqual(payload["counts"]["removed"], 1)
        self.assertEqual(payload["added"][0]["plan"], "team")

    def test_markdown_report(self):
        markdown = render_markdown(self.result)
        self.assertIn("| added | removed | changed | cells | unchanged |", markdown)
        self.assertIn("## Changed cells", markdown)
        self.assertIn("| id=2 | plan | pro | team |", markdown)

    def test_html_shell(self):
        page = build_html(self.result, generated_at=dt.datetime(2026, 12, 17, 9, 30))
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("Codifyre AI", page)
        self.assertIn("2026-12-17 09:30", page)
        self.assertIn("MIT licensed", page)

    def test_html_theme_toggle(self):
        page = build_html(self.result)
        self.assertIn('id="theme-toggle"', page)
        self.assertIn("localStorage", page)
        self.assertIn("classList.toggle", page)
        self.assertNotIn('<body class="dark"', page)

    def test_html_escapes_values(self):
        page = build_html(self.result)
        self.assertNotIn("<script>alert(1)", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_html_external_assets_are_fonts_only(self):
        import re

        page = build_html(self.result)
        self.assertNotIn("@import", page)
        self.assertNotIn('src="http', page)
        for href in re.findall(r'<link[^>]+href="([^"]+)"', page):
            host = href.split("//")[-1].split("/")[0]
            self.assertIn(host, ("fonts.googleapis.com", "fonts.gstatic.com"), href)

    def test_html_shows_counts(self):
        page = build_html(self.result)
        self.assertIn("Changed cells", page)
        self.assertIn("Added rows", page)
        self.assertIn("Removed rows", page)


if __name__ == "__main__":
    unittest.main()
