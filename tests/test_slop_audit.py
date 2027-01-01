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

    def test_compact_has_every_finding_at_half_the_length(self):
        res = slop.audit(os.path.join(FIX, "sloppy"), config=False)
        text = slop.render_compact(res)
        self.assertLess(len(text), 0.55 * len(slop.render_md(res)))
        lines = text.splitlines()
        groups = [g for g in res["groups"] if g["tier"] in ("scored", "review")]
        self.assertEqual(sum(l.startswith("- ") for l in lines), len(groups))
        for g in groups:
            self.assertTrue(any(l.startswith("- ") and g["locations"][0] in l for l in lines), g["locations"])
        for i in res["indicators"]:   # the advice of a tripped rule is there once, even when it is in two sections
            self.assertEqual(text.count(i["do_instead"]), 1 if i["findings"] else 0, i["id"])
        self.assertIn("FINDINGS, score %d/100" % res["summary"]["score"], lines[0])
        self.assertEqual(run_cli(os.path.join(FIX, "sloppy"), "--format", "compact", "--no-config").stdout.count("SLOP-28"), 2)

    def test_compact_shows_waivers_limits_and_a_clean_result(self):
        res = audit_files({"a.html": PAGE % "".join("<p>It is really %s.</p>\n" % w for w in ("big", "red", "old"))})
        self.assertIn("and 1 more", slop.render_compact(res, 2))
        waived = audit_files({"a.html": PAGE % '<!-- slop-ignore SLOP-32 reason:"quote" -->\n<p>It is really big.</p>'})
        self.assertIn("## Waived\n- SLOP-32 a.html", slop.render_compact(waived))
        self.assertIn("CLEAN", slop.render_compact(audit_files({"a.html": PAGE % "<p>Oak table, 180 cm.</p>"})))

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

    def test_copy_inside_a_jsx_component_is_read(self):
        hero = ('export default function Hero({ name }: { name: string }) {\n  return (\n    <section>\n'
                '      <h1>Unlock the power of seamless workflows</h1>\n'
                '      <p>Elevate your team. Built for scale. Trusted by thousands.</p>\n'
                '      <p>Join 10,000+ happy customers, {name}, who boosted productivity by 300%.</p>\n'
                '    </section>\n  );\n}\n')
        for ext in (".tsx", ".jsx"):
            self.assertTrue({"SLOP-12", "SLOP-33"} <= tripped(audit_files({"Hero" + ext: hero})), ext)

    def test_jsx_code_is_not_copy(self):
        code = ('type Item = { id: string; name: string };\n'
                'function score(a: number, b: number): number {\n'
                '  // a quiet helper: keeps the real total when a > b, and the gap when a < b\n'
                '  if (a > b && b < 10) return a - b;\n'
                '  return a;\n}\n'
                'export function List({ items }: { items: Item[] }) {\n'
                '  const [filter, setFilter] = useState<string>("");\n'
                '  const map = new Map<string, Item>(items.map((i) => [i.id, i]));\n'
                '  const quiet = map.size > 2 ? 1 : 0;\n'
                '  return (\n    <ul>\n'
                '      {items.map((item) => (\n        <li key={item.id}>{item.name} ({score(map.size, 3)})</li>\n      ))}\n'
                '      {items.length > 0 && <li>{items.length} matches</li>}\n'
                '    </ul>\n  );\n}\n')
        ctx = slop.Ctx("List.tsx", ".tsx", code)
        self.assertEqual(" ".join(ctx.view("text").split()), "( ) matches")
        self.assertNotIn("SLOP-27", tripped(audit_files({"List.tsx": code})))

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

    def test_icon_close_button_is_not_a_pill(self):
        modal = ('<div class="relative"><button class="absolute top-4 right-4 w-9 h-9 rounded-full" aria-label="Close">'
                 '✕</button>\n<h2>New to wargaming?</h2></div>\n')
        self.assertNotIn("SLOP-02", self.audit_html(modal))
        icon_only = '<button class="rounded-full" aria-label="Close">✕</button>\n<h2>Settings</h2>\n'
        self.assertNotIn("SLOP-02", self.audit_html(icon_only))

    def test_multi_letter_initials_are_names(self):
        self.assertNotIn("SLOP-22", self.audit_html("<h3>2. Gergely Sz.</h3>\n"))
        self.assertNotIn("SLOP-34", self.audit_html("<p>Gergely Sz.</p>\n"))
        self.assertNotIn("SLOP-34", self.audit_html("<option>Select Set...</option>\n"))
        self.assertIn("SLOP-22", self.audit_html("<h2>Ship faster.</h2>\n"))

    def test_dimensions_and_css_values_are_not_stats(self):
        self.assertNotIn("SLOP-33", self.audit_html("<p>Oval bases: 60 × 35mm and 30 x 60mm.</p>\n"))
        self.assertNotIn("SLOP-33", self.audit_html("<table><tr><td>3x</td></tr></table>\n"))
        self.assertNotIn("SLOP-33", self.audit_html("<p>If several entries reach 100%, the jury decides.</p>\n"))
        self.assertIn("SLOP-33", self.audit_html("<p>We make teams 3x more productive.</p>\n"))
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "c.js"), "const bg = { a: 'color-mix(in srgb, var(--x) 30%, transparent)' };\n")
            self.assertNotIn("SLOP-33", tripped(slop.audit(d)))

    def test_strings_inside_js_comments_are_not_copy(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.js"), '// Homepage "I\'m really new to wargaming" button -> modal\n'
                                           '// TOW\'s unit_size is free text ("5+", "1-3")\nconst x = 1;\n')
            self.assertFalse({"SLOP-32", "SLOP-33"} & tripped(slop.audit(d)))
            write(os.path.join(d, "a.js"), 'el.textContent = "It is really fast and simple";\n')
            self.assertIn("SLOP-32", tripped(slop.audit(d)))

    def test_pause_only_observer_is_not_a_reveal(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.js"), "let visible = true;\nnew IntersectionObserver(([e]) => { visible = e.isIntersecting; },"
                                           " { threshold: 0.15 }).observe(stage);\n")
            self.assertNotIn("SLOP-35", tripped(slop.audit(d)))
            write(os.path.join(d, "a.js"), "new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) "
                                           "e.target.classList.add('visible'); })).observe(el);\n")
            self.assertIn("SLOP-35", tripped(slop.audit(d)))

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


def audit_page(body, head=""):
    """Tripped rules for one English page with this <head> extra and <body> content."""
    with tempfile.TemporaryDirectory() as d:
        write(os.path.join(d, "index.html"),
              '<!doctype html><html lang="en"><head><title>T</title>%s</head><body>\n%s\n</body></html>\n' % (head, body))
        return tripped(slop.audit(d))


class FalsePositives(unittest.TestCase):
    """Each known false positive sits next to a true positive of the same rule, so a filter that
    goes too far fails here as surely as one that goes missing."""

    def test_fixture_leaves_only_the_brand_colour(self):
        res = slop.audit(os.path.join(FIX, "false-positives"))
        self.assertEqual(tripped(res), {"SLOP-25"})
        for rid in ("SLOP-03", "SLOP-12", "SLOP-21", "SLOP-22", "SLOP-30", "SLOP-32", "SLOP-33", "SLOP-34", "SLOP-35"):
            self.assertIn(rid, res["summary"]["skipped"], rid)

    def test_italics_in_quotations(self):
        quote = '<blockquote class="italic"><p>Good.</p></blockquote>\n' * 3
        self.assertNotIn("SLOP-03", audit_page(quote))
        self.assertIn("SLOP-03", audit_page('<p class="italic">Our story.</p>\n' * 3))

    def test_quote_bar_versus_accent_border(self):
        self.assertNotIn("SLOP-30", audit_page('<blockquote class="border-l-4 pl-4"><p>Good work.</p></blockquote>'))
        self.assertIn("SLOP-30", audit_page('<blockquote class="border-l-4 border-l-orange-500"><p>Good work.</p></blockquote>'))
        self.assertIn("SLOP-30", audit_page('<div class="border-l-4 pl-4"><p>Callout.</p></div>'))

    def test_real_in_quotes_and_other_languages(self):
        self.assertNotIn("SLOP-32", audit_page("<blockquote><p>It is really pretty.</p></blockquote>"))
        self.assertNotIn("SLOP-32", audit_page('<p lang="hu">Ez truly egy idézet.</p>'))
        self.assertIn("SLOP-32", audit_page("<p>It is really pretty.</p>"))

    def test_percent_score_rules_and_suffixes(self):
        self.assertNotIn("SLOP-33", audit_page("<p>The best possible score is a 100% result in every category.</p>"))
        self.assertNotIn("SLOP-33", audit_page('<p lang="hu">A 100%-os teljesítéshez minden lépés kell.</p>'))
        self.assertIn("SLOP-33", audit_page("<p>Payments arrive 50% faster.</p>"))

    def test_heading_with_an_initial(self):
        self.assertNotIn("SLOP-22", audit_page("<h2>1. Ábel K.</h2>"))
        self.assertIn("SLOP-22", audit_page("<h2>Ship it today.</h2>"))

    def test_two_words_in_labels_and_names(self):
        self.assertNotIn("SLOP-34", audit_page("<ul><li>First version.</li></ul><footer><p>Thank you!</p></footer><p>Zsófia S.</p>"))
        self.assertIn("SLOP-34", audit_page("<p>Zero effort.</p>"))

    def test_loader_keyframes(self):
        css = "<style>@keyframes %s { 50%% { opacity: .4 } }</style>"
        self.assertNotIn("SLOP-28", audit_page("<p>x</p>", css % "skel-pulse"))
        self.assertIn("SLOP-28", audit_page("<p>x</p>", css % "pulse"))

    def test_centering_toggle_is_not_a_scroll_reveal(self):
        toggle = '<button class="absolute left-1/2 -translate-x-1/2 opacity-0 pointer-events-none transition-opacity">v</button>'
        self.assertNotIn("SLOP-35", audit_page(toggle))
        self.assertNotIn("SLOP-35", audit_page('<div class="opacity-0 -translate-y-1/2 top-1/2"></div>'))
        self.assertIn("SLOP-35", audit_page('<section class="opacity-0 translate-y-8 transition duration-700">Hi</section>'))

    def test_flat_and_hairline_gradients(self):
        css = "<style>.a { background-image: %s; %s }</style>"
        self.assertNotIn("SLOP-21", audit_page("<p>x</p>", css % ("linear-gradient(90deg, var(--gold), var(--gold))", "")))
        self.assertNotIn("SLOP-21", audit_page("<p>x</p>", css % ("linear-gradient(90deg, red, orange)", "background-size: 100% 2px;")))
        self.assertIn("SLOP-21", audit_page("<p>x</p>", css % ("linear-gradient(90deg, red, orange)", "")))

    def test_long_text_in_details_or_another_language(self):
        long_p = "<p%s>" + "word " * 130 + "</p>"
        self.assertNotIn("SLOP-12", audit_page("<details><summary>Notes</summary>%s</details>" % (long_p % "")))
        self.assertNotIn("SLOP-12", audit_page(long_p % ' lang="hu"'))
        self.assertIn("SLOP-12", audit_page(long_p % ""))

    def test_accented_words_stay_whole(self):
        self.assertEqual(slop.WORD_RX.findall("miniatúra első lépésben"), ["miniatúra", "első", "lépésben"])


def status(res, rid):
    return next(i["status"] for i in res["indicators"] if i["id"] == rid)


def audit_files(files, config=False, today="2027-01-01"):
    """Audit a throwaway project {relative path: content}; config=False ignores any .slop-audit.json."""
    with tempfile.TemporaryDirectory() as d:
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
            write(os.path.join(d, rel), text)
        return slop.audit(d, config=config, today=today)


PAGE = '<!doctype html><html lang="en"><head><title>T</title></head><body>\n%s\n</body></html>\n'


class ProjectConfig(unittest.TestCase):
    def test_brand_colour_is_waived_not_silenced(self):
        fp = os.path.join(FIX, "false-positives")
        res = slop.audit(fp, config={"brand": {"allow_colors": ["#F2EBD9", "#e8dfc6"]}})
        self.assertEqual(status(res, "SLOP-25"), "WAIVED")
        self.assertEqual((res["summary"]["verdict"], res["summary"]["score"]), ("CLEAN", 0))
        self.assertEqual(res["summary"]["by_tier"]["waived"], 1)
        self.assertIn("brand colour", render(res))
        self.assertEqual(status(slop.audit(fp, config={"brand": {"allow_colors": ["#ffffff"]}}), "SLOP-25"), "TRIPPED")

    def test_waiver_expiry(self):
        cfg = {"ignore": [{"rule": "SLOP-32", "reason": "client quote", "expires": "2027-06-01"}]}
        files = {"index.html": PAGE % "<p>It is really pretty.</p>"}
        self.assertEqual(status(audit_files(files, cfg, today="2027-05-31"), "SLOP-32"), "WAIVED")
        res = audit_files(files, cfg, today="2027-06-02")
        self.assertEqual(status(res, "SLOP-32"), "TRIPPED")
        self.assertTrue(any("waiver expired 2027-06-01" in n for n in res["summary"]["notes"]))

    def test_path_and_selector_waivers(self):
        files = {"index.html": PAGE % '<p class="ugc note">It is really pretty.</p>\n<p>Really good.</p>',
                 "legacy/old.html": PAGE % "<p>It is really old.</p>"}
        res = audit_files(files, {"ignore_selectors": ["p.ugc"],
                                  "ignore": [{"rule": "SLOP-32", "path": "legacy/**", "reason": "frozen pages"}]})
        tiers = sorted((f["file"], f["tier"]) for f in res["findings"] if f["rule"] == "SLOP-32")
        self.assertEqual(tiers, [("index.html", "scored"), ("index.html", "waived"), ("legacy/old.html", "waived")])

    def test_levels(self):
        files = {"index.html": PAGE % "<p>It is really pretty.</p>"}
        self.assertEqual(status(audit_files(files, {"levels": {"SLOP-32": "info"}}), "SLOP-32"), "INFO")
        res = audit_files(files, {"levels": {"SLOP-32": "off"}})
        self.assertEqual(res["summary"]["indicators_checked"], 34)
        self.assertEqual(audit_files(files, {"levels": {"SLOP-32": "error"}})["summary"]["error_rules"], ["SLOP-32"])

    def test_default_language(self):
        files = {"index.html": "<html><body><p>Ez really egy mondat.</p></body></html>\n"}
        self.assertEqual(status(audit_files(files), "SLOP-32"), "TRIPPED")
        self.assertEqual(status(audit_files(files, {"lang": ["hu", "en"]}), "SLOP-32"), "clean")

    def test_discovery_stops_at_the_repo_root(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "repo", ".git"))
            os.makedirs(os.path.join(d, "repo", "site"))
            write(os.path.join(d, "repo", "site", "index.html"), PAGE % "<p>It is really pretty.</p>")
            write(os.path.join(d, ".slop-audit.json"), '{"levels": {"SLOP-32": "off"}}')
            self.assertIsNone(slop.audit(os.path.join(d, "repo", "site"))["config"])
            write(os.path.join(d, "repo", ".slop-audit.json"), '{"levels": {"SLOP-32": "info"}}')
            res = slop.audit(os.path.join(d, "repo", "site"))
            self.assertTrue(res["config"].endswith(".slop-audit.json"))
            self.assertEqual(status(res, "SLOP-32"), "INFO")
            self.assertEqual(status(slop.audit(os.path.join(d, "repo", "site"), config=False), "SLOP-32"), "TRIPPED")

    def test_bad_config(self):
        for bad in ({"colours": []}, {"levels": {"SLOP-99": "info"}}, {"ignore": [{"reason": "x"}]},
                    {"ignore_selectors": ["div > p"]}, {"ignore": [{"rule": "SLOP-01", "expires": "soon"}]}):
            with self.assertRaises(slop.ConfigError, msg=bad):
                slop.parse_config(bad)
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "index.html"), PAGE % "<p>x</p>")
            write(os.path.join(d, ".slop-audit.json"), "{not json")
            self.assertEqual(run_cli(d).returncode, 2)
            self.assertEqual(run_cli(d, "--no-config").returncode, 0)


SERIF = "h1 { font-family: 'Instrument Serif', serif; }\n"


class InlineWaiversAndBaseline(unittest.TestCase):
    def tiers(self, res, rid):
        return [(f["tier"], f["note"]) for f in res["findings"] if f["rule"] == rid]

    def test_inline_reason_makes_a_visible_waiver(self):
        css = '/* slop-ignore SLOP-05 reason:"licensed brand font" expires:2027-06-01 */\n' + SERIF
        res = audit_files({"a.css": css}, today="2027-05-31")
        self.assertEqual(status(res, "SLOP-05"), "WAIVED")
        self.assertEqual(self.tiers(res, "SLOP-05"), [("waived", "slop-ignore: licensed brand font (until 2027-06-01)")])
        self.assertEqual(res["summary"]["inline_waivers"]["waived"], 1)

    def test_expired_inline_waiver_resurfaces_with_the_date(self):
        css = "/* slop-ignore SLOP-05 reason='brand' expires=2027-06-01 */\n" + SERIF
        res = audit_files({"a.css": css}, today="2027-06-02")
        self.assertEqual(status(res, "SLOP-05"), "TRIPPED")
        self.assertTrue(any("expired 2027-06-01" in f["message"] for f in res["findings"] if f["rule"] == "SLOP-05"))
        self.assertTrue(any("a.css:2 SLOP-05 expired 2027-06-01" in n for n in res["summary"]["notes"]))

    def test_reasonless_inline_waiver_still_drops_but_is_counted(self):
        res = audit_files({"a.css": "/* slop-ignore SLOP-05 */\n" + SERIF})
        self.assertEqual(status(res, "SLOP-05"), "clean")
        self.assertGreaterEqual(res["summary"]["inline_waivers"]["no_reason"], 1)
        self.assertTrue(any("without a reason" in n for n in res["summary"]["notes"]))

    def test_file_level_waiver_with_reason(self):
        css = '/* slop-ignore-file SLOP-05 reason:"vendor theme" */\n.a{}\n' + SERIF
        res = audit_files({"a.css": css})
        self.assertEqual(self.tiers(res, "SLOP-05"), [("waived", "slop-ignore: vendor theme")])

    def test_baseline_waives_known_and_reports_new(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.css"), SERIF)
            base = os.path.join(d, "baseline.json")  # .json is not scanned
            self.assertEqual(run_cli(d, "--no-config", "--write-baseline", base).returncode, 0)
            self.assertEqual(run_cli(d, "--no-config", "--baseline", base, "--fail-on", "1").returncode, 0)
            # moving the finding down a line keeps it known
            write(os.path.join(d, "a.css"), "\n\n" + SERIF)
            self.assertEqual(run_cli(d, "--no-config", "--baseline", base, "--fail-on", "1").returncode, 0)
            write(os.path.join(d, "b.css"), ".hero { background: linear-gradient(90deg, #7c3aed, #ec4899); }\n")
            out = run_cli(d, "--no-config", "--baseline", base, "--fail-on", "1", "--format", "json")
            self.assertEqual(out.returncode, 1)
            data = json.loads(out.stdout)
            self.assertEqual(data["summary"]["baseline"], {"known": 1, "matched": 1, "no_longer_found": 0})
            live = {f["file"] for f in data["findings"] if f["tier"] == "scored"}
            self.assertEqual(live, {"b.css"})

    def test_bad_baseline_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "a.css"), SERIF)
            write(os.path.join(d, "x.json"), '{"fingerprints": "nope"}')
            self.assertEqual(run_cli(d, "--baseline", os.path.join(d, "x.json")).returncode, 2)
            self.assertEqual(run_cli(d, "--baseline", os.path.join(d, "missing.json")).returncode, 2)


FILLER_P = "<p>We leverage seamless, cutting-edge tools.</p>"


class CssRuleWeight(unittest.TestCase):
    """A CSS rule counts once per element it styles in the same file, not once per declaration."""
    CARDS = "".join('<div class="card"><h3>Plan %d</h3><p>Text %d</p></div>' % (i, i) for i in range(3))

    def page(self, css, body=None):
        return {"i.html": '<!doctype html><html lang="en"><head><title>T</title><style>%s</style></head><body>\n%s\n</body></html>\n'
                % (css, self.CARDS if body is None else body)}

    def test_one_italic_rule_on_three_cards(self):
        res = audit_files(self.page(".card p { font-style: italic; }"))
        self.assertEqual(status(res, "SLOP-03"), "REVIEW")
        self.assertIn("font-style: italic (on 3 elements in file)",
                      [f["message"] for f in res["findings"] if f["rule"] == "SLOP-03"])
        one = '<div class="card"><p>Only one</p></div>'
        self.assertEqual(status(audit_files(self.page(".card p { font-style: italic; }", one)), "SLOP-03"), "clean")

    def test_unsupported_selectors_and_css_files_count_once(self):
        self.assertEqual(status(audit_files(self.page(".card p:hover { font-style: italic; }")), "SLOP-03"), "clean")
        files = {"site.css": ".card p { font-style: italic; }", "i.html": PAGE % self.CARDS}
        self.assertEqual(status(audit_files(files), "SLOP-03"), "clean")   # a stylesheet alone has no elements to count

    def test_filled_cards_but_not_buttons(self):
        card = "border: 1px solid #ddd; border-radius: 24px; background: #fafafa;"
        self.assertEqual(status(audit_files(self.page(".card { %s }" % card)), "SLOP-10"), "REVIEW")
        buttons = "".join('<a class="btn">Go %d</a>' % i for i in range(3))
        self.assertEqual(status(audit_files(self.page(".btn { %s }" % card, buttons)), "SLOP-10"), "clean")
        small = "border: 1px solid #ddd; border-radius: 8px; background: #fafafa;"
        self.assertEqual(status(audit_files(self.page(".card { %s }" % small)), "SLOP-10"), "clean")


class LanguageAndLexicon(unittest.TestCase):
    def page(self, lang, body):
        return '<!doctype html><html lang="%s"><head><title>T</title></head><body>\n%s\n</body></html>\n' % (lang, body)

    def test_filler_only_judged_in_its_language(self):
        self.assertEqual(status(audit_files({"i.html": self.page("hu", FILLER_P)}), "SLOP-12"), "clean")
        self.assertEqual(status(audit_files({"i.html": self.page("en", FILLER_P)}), "SLOP-12"), "REVIEW")
        mixed = self.page("en", '<div lang="hu">%s</div>' % FILLER_P)
        res = audit_files({"i.html": mixed})
        self.assertEqual(status(res, "SLOP-12"), "clean")
        self.assertIn("in another language", res["summary"]["skipped"]["SLOP-12"])

    def test_project_lexicon_adds_a_language(self):
        body = "<p>Prémium minőség, prémium élmény, prémium szolgáltatás.</p>"
        files = {"i.html": self.page("hu", body)}
        self.assertEqual(status(audit_files(files), "SLOP-12"), "clean")
        res = audit_files(files, {"lexicon": {"hu": {"filler": ["prémium"]}}})
        self.assertEqual(status(res, "SLOP-12"), "REVIEW")
        msgs = [f["message"] for f in res["findings"] if f["rule"] == "SLOP-12"]
        self.assertEqual(msgs, ["AI-style filler phrase (x3 in file)"])   # one line: one finding

    def test_project_lexicon_extends_english(self):
        files = {"i.html": self.page("en", "<p>Our synergy creates synergy and more synergy.</p>")}
        self.assertEqual(status(audit_files(files, {"lexicon": {"en": {"filler": ["synergy"]}}}), "SLOP-12"), "REVIEW")
        two = {"i.html": self.page("en", "<p>Hello there.</p><p>Big plans.</p><p>Go now.</p>")}
        self.assertNotEqual(status(audit_files(two), "SLOP-34"), "clean")
        cfg = {"lexicon": {"en": {"courtesy": ["hello there", "big plans", "go now"]}}}
        self.assertEqual(status(audit_files(two, cfg), "SLOP-34"), "clean")

    def test_bad_lexicon(self):
        for bad in ({"lexicon": []}, {"lexicon": {"hu": {"fillers": ["x"]}}}, {"lexicon": {"hu": {"filler": "x"}}},
                    {"lexicon": {"not a code": {"filler": ["x"]}}}):
            with self.assertRaises(slop.ConfigError, msg=bad):
                slop.parse_config(bad)

    def test_list_rules_marks_language_sensitive(self):
        out = run_cli("--list-rules").stdout
        marked = {l.split()[0] for l in out.splitlines() if "language-sensitive)" in l}
        self.assertEqual(marked, {r.id for r in slop.RULES if r.lang_sensitive})
        self.assertEqual(marked, {"SLOP-12", "SLOP-32", "SLOP-34"})


def render(res):
    return slop.render_md(res)


class TiersAndGrouping(unittest.TestCase):
    def test_shared_snippet_is_one_unique_finding(self):
        files = {"%s.html" % n: PAGE % "<p>It is really pretty.</p>" for n in ("a", "b", "c")}
        res = audit_files(files)
        g = [g for g in res["groups"] if g["rule"] == "SLOP-32"]
        self.assertEqual((len(g), len(g[0]["locations"])), (1, 3))
        self.assertEqual((res["summary"]["total_findings"], res["summary"]["unique_findings"]), (3, 1))
        self.assertIn("x3 in 3 file(s)", render(res))

    def test_review_only_is_incomplete_and_unscored(self):
        res = audit_files({"index.html": PAGE % "<p>The rate rose to 37% this year.</p>"})
        self.assertEqual(status(res, "SLOP-33"), "REVIEW")
        self.assertEqual((res["summary"]["verdict"], res["summary"]["score"]), ("INCOMPLETE", 0))

    def test_volume_heuristics_are_info(self):
        res = slop.audit(os.path.join(FIX, "sloppy"), config=False)
        for rid in sorted(slop.DEFAULT_INFO):
            self.assertEqual(status(res, rid), "INFO", rid)
        self.assertLess(res["summary"]["score"], res["summary"]["legacy_score"])

    def test_fail_on_counts_scored_indicators_only(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "index.html"), PAGE % "<p>The rate rose to 37% this year.</p>")
            self.assertEqual(run_cli(d, "--fail-on", "1").returncode, 0)
            write(os.path.join(d, ".slop-audit.json"), '{"levels": {"SLOP-33": "error"}}')
            self.assertEqual(run_cli(d).returncode, 1)


class Sarif(unittest.TestCase):
    def sarif(self, path, *args):
        out = run_cli(path, "--format", "sarif", *args)
        return out.returncode, json.loads(out.stdout)

    def test_structure_and_levels(self):
        code, doc = self.sarif(os.path.join(FIX, "sloppy"))
        self.assertEqual((code, doc["version"]), (0, "2.1.0"))
        run = doc["runs"][0]
        rules = run["tool"]["driver"]["rules"]
        self.assertEqual([r["id"] for r in rules], [r.id for r in slop.RULES])
        self.assertEqual(run["tool"]["driver"]["version"], slop.__version__)
        res = slop.audit(os.path.join(FIX, "sloppy"))
        live = [f for f in res["findings"] if f["tier"] != "info"]
        self.assertEqual(len(run["results"]), len(live))
        for r in run["results"]:
            self.assertEqual(rules[r["ruleIndex"]]["id"], r["ruleId"])
            tier = r["properties"]["tier"]
            sev = slop.RULES_BY_ID[r["ruleId"]].severity
            want = ("error" if sev == "high" else "warning") if tier == "scored" else "note"
            self.assertEqual(r["level"], want)
            loc = r["locations"][0]["physicalLocation"]
            self.assertGreaterEqual(loc["region"]["startLine"], 1)
            self.assertFalse(os.path.isabs(loc["artifactLocation"]["uri"]))
            self.assertNotIn("\\", loc["artifactLocation"]["uri"])
        self.assertEqual(len({r["partialFingerprints"]["slopAudit/v1"] for r in run["results"]}), len(run["results"]))

    def test_uri_is_relative_to_the_working_directory(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "site", "css"))
            write(os.path.join(d, "site", "css", "a.css"), ".x { background: linear-gradient(90deg, #7c3aed, #ec4899); }\n")
            res = slop.audit(os.path.join(d, "site"), config=False)
            cwd = os.getcwd()
            try:
                os.chdir(d)
                doc = json.loads(slop.render_sarif(res))
            finally:
                os.chdir(cwd)
            uris = {r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] for r in doc["runs"][0]["results"]}
            self.assertEqual(uris, {"site/css/a.css"})

    def test_waived_is_a_suppressed_note(self):
        fp = os.path.join(FIX, "false-positives")
        res = slop.audit(fp, config={"brand": {"allow_colors": ["#F2EBD9", "#e8dfc6"]}})
        results = json.loads(slop.render_sarif(res))["runs"][0]["results"]
        waived = [r for r in results if r["properties"]["tier"] == "waived"]
        self.assertEqual(len(waived), 1)
        self.assertEqual(waived[0]["level"], "note")
        self.assertEqual(waived[0]["suppressions"][0]["kind"], "external")
        self.assertIn("brand colour", waived[0]["suppressions"][0]["justification"])

    def test_clean_has_no_results_and_fail_on_still_applies(self):
        self.assertEqual(self.sarif(os.path.join(FIX, "clean"), "--fail-on", "1"), (0, self.sarif(os.path.join(FIX, "clean"))[1]))
        self.assertEqual(self.sarif(os.path.join(FIX, "clean"))[1]["runs"][0]["results"], [])
        self.assertEqual(self.sarif(os.path.join(FIX, "sloppy"), "--fail-on", "1")[0], 1)


class Packaging(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_action_passes_every_input_through_env(self):
        action = self.read("action.yml")
        inputs = __import__("re").findall(r"(?m)^  ([a-z-]+):\n    description:", action.split("\noutputs:")[0])
        self.assertIn("fail-on", inputs)
        run_block = action.split("    run: |", 1)[1]
        self.assertNotIn("${{", run_block, "inputs must reach the shell through env, never inline")
        for name in inputs:
            if name != "python-version":
                self.assertIn("${{ inputs.%s }}" % name, action, name)
        self.assertIn("scripts/slop_audit.py", action)

    def test_pre_commit_entry_is_the_console_script(self):
        self.assertIn("entry: slop-audit", self.read(".pre-commit-hooks.yaml"))
        self.assertIn('slop-audit = "slop_audit:main"', self.read("pyproject.toml"))

    def test_plugin_manifest_version(self):
        plugin = json.loads(self.read(".claude-plugin", "plugin.json"))
        self.assertEqual(plugin["version"], slop.__version__)


class DocsInSync(unittest.TestCase):
    def test_rule_count_matches_the_docs(self):
        n = len(slop.RULES)
        for name in ("README.md", "SKILL.md"):
            with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                self.assertIn("%d " % n, fh.read(), name)
        listed = [l for l in run_cli("--list-rules").stdout.splitlines() if l.startswith("SLOP-")]
        self.assertEqual(len(listed), n)

    def test_reference_has_a_section_per_rule(self):
        with open(os.path.join(ROOT, "references", "slop-indicators.md"), encoding="utf-8") as fh:
            ref = fh.read()
        for r in slop.RULES:
            self.assertRegex(ref, r"(?m)^#+ .*%s\b" % r.id, r.id)


if __name__ == "__main__":
    unittest.main()
