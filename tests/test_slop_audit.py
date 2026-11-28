"""Tests for scripts/slop_audit.py. Run: python -m unittest discover -s tests -v"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "slop_audit.py")
FIX = os.path.join(ROOT, "tests", "fixtures")

spec = importlib.util.spec_from_file_location("slop_audit", SCRIPT)
slop = importlib.util.module_from_spec(spec)
sys.modules["slop_audit"] = slop
spec.loader.exec_module(slop)


def write(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def tripped(res):
    return {i["id"] for i in res["indicators"] if i["tripped"]}


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, encoding="utf-8")


class RuleTable(unittest.TestCase):
    def test_35_unique_rules(self):
        ids = [r.id for r in slop.RULES]
        self.assertEqual(ids, ["SLOP-%02d" % n for n in range(1, 36)])
        for r in slop.RULES:
            self.assertTrue(r.pats or r.check, r.id)
            self.assertIn(r.severity, slop.LEVELS)

    def test_reference_covers_every_rule(self):
        with open(os.path.join(ROOT, "references", "slop-indicators.md"), encoding="utf-8") as fh:
            ref = fh.read()
        for r in slop.RULES:
            self.assertIn(r.id, ref)


class Fixtures(unittest.TestCase):
    def test_sloppy_trips_many_rules(self):
        res = slop.audit(os.path.join(FIX, "sloppy"))
        self.assertGreaterEqual(len(tripped(res)), 30)
        for rid in ("SLOP-02", "SLOP-04", "SLOP-05", "SLOP-06", "SLOP-15", "SLOP-21", "SLOP-22", "SLOP-26",
                    "SLOP-27", "SLOP-28", "SLOP-29", "SLOP-30", "SLOP-35"):
            self.assertIn(rid, tripped(res), rid)
        self.assertGreaterEqual(res["summary"]["score"], 50)

    def test_clean_trips_almost_nothing(self):
        res = slop.audit(os.path.join(FIX, "clean"))
        self.assertLessEqual(len(tripped(res)), 1)
        self.assertEqual(res["summary"]["total_findings"], 0)

    def test_findings_have_location_and_confidence(self):
        res = slop.audit(os.path.join(FIX, "sloppy"))
        for f in res["findings"]:
            self.assertGreaterEqual(f["line"], 1)
            self.assertIn(f["confidence"], slop.LEVELS)
            self.assertTrue(f["file"] and f["snippet"])


class Options(unittest.TestCase):
    def test_ignore_rule_and_glob(self):
        res = slop.audit(os.path.join(FIX, "sloppy"), ignore=["SLOP-05", "*.css"])
        self.assertNotIn("SLOP-05", tripped(res))
        self.assertTrue(all(not f["file"].endswith(".css") for f in res["findings"]))
        self.assertEqual(res["summary"]["indicators_checked"], 34)

    def test_min_severity_and_confidence(self):
        res = slop.audit(os.path.join(FIX, "sloppy"), min_severity="high")
        self.assertTrue(all(i["severity"] == "high" for i in res["indicators"]))
        res = slop.audit(os.path.join(FIX, "sloppy"), min_confidence="high")
        self.assertTrue(all(f["confidence"] == "high" for f in res["findings"]))

    def test_cli_fail_on_exit_codes(self):
        self.assertEqual(run_cli(os.path.join(FIX, "sloppy"), "--fail-on", "5").returncode, 1)
        self.assertEqual(run_cli(os.path.join(FIX, "clean"), "--fail-on", "1").returncode, 0)
        self.assertEqual(run_cli(os.path.join(FIX, "sloppy")).returncode, 0)
        self.assertEqual(run_cli("/definitely/not/here").returncode, 2)

    def test_cli_json_and_md(self):
        out = run_cli(os.path.join(FIX, "sloppy"), "--format", "json")
        data = json.loads(out.stdout)
        self.assertEqual(len(data["indicators"]), 35)
        md = run_cli(os.path.join(FIX, "sloppy"), "--format", "md").stdout
        self.assertIn("## Summary", md)
        self.assertIn("SLOP-35", md)

    def test_list_rules(self):
        self.assertIn("SLOP-35", run_cli("--list-rules").stdout)


class Walking(unittest.TestCase):
    def test_skips_vendor_dirs_and_minified(self):
        with tempfile.TemporaryDirectory() as d:
            for sub in ("node_modules/x", "dist", "build", ".git", "vendor", "src"):
                os.makedirs(os.path.join(d, sub))
            bad = "h1 { letter-spacing: -0.05em; }\n"
            for sub in ("node_modules/x", "dist", "build", ".git", "vendor"):
                write(os.path.join(d, sub, "a.css"), bad)
            write(os.path.join(d, "src", "app.min.css"), bad)
            write(os.path.join(d, "src", "app.css"), bad)
            res = slop.audit(d)
            self.assertEqual(res["files_scanned"], 1)
            self.assertEqual({f["file"] for f in res["findings"]}, {"src/app.css"})

    def test_suppression_comments(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.css")
            write(p, "/* slop-ignore SLOP-06 */\nh1 { letter-spacing: -0.05em; }\n")
            self.assertNotIn("SLOP-06", tripped(slop.audit(p)))
            write(p, "/* slop-ignore-file */\nh1 { letter-spacing: -0.05em; }\n")
            self.assertEqual(slop.audit(p)["summary"]["total_findings"], 0)

    def test_frameworks_are_parsed(self):
        snippet = '<h1 class="tracking-tighter">A quiet place.</h1>\n'
        with tempfile.TemporaryDirectory() as d:
            exts = (".vue .svelte .astro .php .twig .liquid .hbs .njk .erb .ejs .cshtml .razor .jinja .html .tsx .jsx .htm").split()
            for e in exts:
                write(os.path.join(d, "t" + e), snippet)
            res = slop.audit(d)
            self.assertEqual(res["files_scanned"], len(exts))
            by_file = {}
            for f in res["findings"]:
                by_file.setdefault(f["file"], set()).add(f["rule"])
            for e in exts:
                self.assertTrue({"SLOP-06", "SLOP-22", "SLOP-27"} <= by_file["t" + e], e)

    def test_sourced_stat_is_not_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.html")
            write(p, "<p>Uptime was 99.9% (source: status page, as of 2025).</p>\n")
            self.assertNotIn("SLOP-33", tripped(slop.audit(p)))
            write(p, "<p>We deliver 10x faster builds.</p>\n")
            self.assertIn("SLOP-33", tripped(slop.audit(p)))

    def test_button_link_is_not_a_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.html")
            write(p, '<a class="btn" href="/signup">Start</a>\n<div><b>10x</b> faster payments</div>\n')
            self.assertIn("SLOP-33", tripped(slop.audit(p)))
            write(p, '<div><b>10x</b> faster payments<a href="#fn1"><sup>1</sup></a></div>\n')
            self.assertNotIn("SLOP-33", tripped(slop.audit(p)))
            write(p, "<p>Decorative Collection 24+: the full range of decors.</p>\n")
            self.assertNotIn("SLOP-33", tripped(slop.audit(p)))


class Detection(unittest.TestCase):
    def audit_html(self, html, css=None):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "index.html"), html)
            if css:
                write(os.path.join(d, "site.css"), css)
            return tripped(slop.audit(d))

    def test_pill_with_icon_and_label_line_above_headline(self):
        pill = '<span class="pill"><span class="dot"></span>New in v2</span>\n'
        self.assertIn("SLOP-02", self.audit_html(pill + "<h1>Invoices</h1>\n"))
        self.assertIn("SLOP-02", self.audit_html(pill + "<div>For freelancers</div>\n<h1>Invoices</h1>\n"))
        self.assertNotIn("SLOP-02", self.audit_html(pill + "<p>" + "Long intro text. " * 8 + "</p>\n<h1>Invoices</h1>\n"))

    def test_icon_cards_in_plain_css_grid(self):
        cards = '<section class="cards">' + ''.join(
            '<div><div class="icon">*</div><h3>Feature %d</h3><p>Text.</p></div>' % i for i in range(3)) + '</section>\n'
        self.assertIn("SLOP-31", self.audit_html(cards, ".cards { display: grid; grid-template-columns: repeat(3, 1fr); }\n"))
        self.assertIn("SLOP-31", self.audit_html(cards, ".cards { display: grid; grid-template-columns: 1fr 1fr 1fr; }\n"))
        self.assertNotIn("SLOP-31", self.audit_html(cards, ".cards { display: grid; grid-template-columns: 1fr 2fr; }\n"))

    def test_every_button_has_an_arrow(self):
        both = '<a class="btn" href="#">Start →</a>\n<a class="btn" href="#">Demo →</a>\n'
        self.assertIn("SLOP-23", self.audit_html(both))
        one = '<a class="btn" href="#">Start →</a>\n<a class="btn" href="#">Demo</a>\n'
        self.assertNotIn("SLOP-23", self.audit_html(one))


if __name__ == "__main__":
    unittest.main()
