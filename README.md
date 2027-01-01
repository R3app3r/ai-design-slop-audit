# AI Design Slop Audit

A zero-dependency Python script and agent skill that scans a front-end codebase for **35 recurring "AI design slop" indicators** (`SLOP-01` to `SLOP-35`): trend-font headings, pills above headlines, eyebrow labels, gradient / cream / glow backgrounds, sparkle icons, scroll-fade animations, filler copy, unsourced stats and more.

It reads source files only (HTML, CSS, templates, components). It never runs or renders your site, so every finding has a **confidence** level and should be reviewed by a person. Some indicators (verbose text, over-detailed UI or diagrams) can only be approximated and are marked *heuristic*.

> [!TIP]
> **Built to be cheap to run, for everyday use.**
>
> All detection is done by one plain Python script with regex rules, not by the model. The agent only runs it, reads a short Markdown report and edits the flagged lines, so the skill uses few tokens and works on a small model. No packages, no network, no rendering.
>
> It is an everyday helper for catching generic AI-looking design before you ship, not a professional design review or an accessibility audit. Treat every finding as a prompt to look, and keep your own judgement.

## Preview

![Before and after: a generic AI-styled landing page with 23 scored indicators and a slop score of 69, and the same page redesigned along the rules, which is clean](examples/preview.png)

The same fictional product page twice, section for section, both audited by the script itself. **Before:** trend serif with one italic word, a pill and a pulsing dot above the headline, an uppercase mono eyebrow, cream gradient with a blurry glow, sparkle icons, coloured left borders, numbered cards, unsourced stats, "quiet" and "real" in the copy, two-word fragments and a fade-in on scroll. **After:** still a designed page, not a stripped one: a brand colour, one sans family at normal tracking, a heading that says what the product does, a real product surface (an invoice) instead of decoration, one figure with its source, and the features as an editorial list.

![Close-ups of the hero, buttons, numbers and features, before and after, each labelled with the indicators it tripped and the fix](examples/details.png)

The close-ups put each part side by side at the same zoom, with the indicators the script reported and the *Do instead* fix that replaced them.

A CSS rule counts once for every element it styles in the same file, so the one rule behind the three cards reports the italic card text and the bordered cards (as review items). The large rounded corners still pass: three cards are below the four elements that rule asks for. Rules in a separate stylesheet, or with selectors beyond tag, class, id and attribute, count once. That is why the agent still reviews the page by eye. Both pages are in [`examples/preview/`](examples/preview/): run `python scripts/slop_audit.py examples/preview/before.html` to see the full report.

- Single file: `scripts/slop_audit.py` (Python 3.9+, standard library only)
- Markdown, compact or JSON report, per-indicator findings with `file:line`, snippet, confidence and fix guidance
- Honest scoring: only specific signatures are scored; heuristics are listed for review, volume counts as one info line
- A snippet repeated in many files (shared header, footer) is listed once with every place it occurs
- Optional project config (`.slop-audit.json`): brand colours and fonts, waivers with a reason and an expiry date, rule levels, page language
- CI-friendly exit code (`--fail-on N`, or a rule set to `error`)
- Ships as an agent skill (`SKILL.md`) and works as a plain CLI
- Rules live in one inline table, easy to extend

## Supported stacks

| Stack | Support | Notes |
| --- | --- | --- |
| Static HTML / CSS / SCSS / Sass / Less | Full | Comments stripped, `<style>`, inline `style=""` and `@apply` handled |
| Tailwind CSS (class utilities) | Full | Variants (`md:`, `hover:`), arbitrary values, `clsx` / `cn` / `cva` / `twMerge` calls |
| React / Next.js (`.jsx`, `.tsx`) | Full | `className`, `style={{}}`, JSX text and string literals |
| Vue (`.vue`) | Full | `:class`, `<style>`, template text |
| Svelte (`.svelte`) | Full | `class`, `<style>`, markup text |
| Astro (`.astro`) | Full | Frontmatter is skipped for copy checks |
| Angular templates (`.html`, `[ngClass]`) | Full | Component CSS/SCSS files scanned as usual |
| PHP / WordPress themes (`.php`, `.phtml`) | Full | PHP blocks are masked out of copy checks |
| Shopify Liquid (`.liquid`) | Full | `{% %}` and `{{ }}` masked |
| Twig (`.twig`) | Full | |
| Jinja / Django templates (`.jinja`, `.j2`, `.html`) | Full | |
| Handlebars / Mustache (`.hbs`, `.handlebars`, `.mustache`) | Full | |
| Nunjucks (`.njk`) | Full | |
| ERB (`.erb`) | Full | |
| EJS (`.ejs`) | Full | |
| Razor (`.cshtml`, `.razor`) | Full | `@{ }` and `@code { }` blocks masked |
| CSS-in-JS (styled-components, emotion) | Partial | CSS inside `styled.x\`\``, `css\`\``, `keyframes\`\`` and `style={{}}` is scanned; object-style or runtime-built styles are not |
| Utility frameworks other than Tailwind (UnoCSS, Windi, Tachyons, Bootstrap utilities) | Partial | Tailwind-compatible class names match; framework-specific names do not |
| Plain `.js` / `.ts` | Limited | Only scroll-reveal hooks, theme colours and string-literal copy |
| Runtime-only rendered content (CMS data, API text, client-side generated DOM) | Not supported | Audit the rendered HTML separately |
| Site builders (Webflow, Wix, Squarespace) | Not supported | Unless you export the code |
| Canvas / WebGL / video / images | Not supported | Image content (dither, glow, sparkles baked into pictures) is invisible; file names are checked |

## Install

### As an agent skill

Clone it into the skills directory of your agent under the skill's name:

```bash
# Claude Code (user level; use .claude/skills/ inside a project for project level)
git clone https://github.com/R3app3r/ai-design-slop-audit ~/.claude/skills/ai-design-slop-audit

# Cursor
git clone https://github.com/R3app3r/ai-design-slop-audit .cursor/skills/ai-design-slop-audit

# Codex-style agents (any agent that loads SKILL.md folders)
git clone https://github.com/R3app3r/ai-design-slop-audit <agent-skills-dir>/ai-design-slop-audit
```

Then ask the agent to "audit this project for AI design slop". `SKILL.md` tells it when to run the script, how to read the report, how to triage false positives and how to fix findings.

### As a Claude Code plugin

The repository is also a plugin marketplace with one plugin:

```bash
claude plugin marketplace add R3app3r/ai-design-slop-audit
claude plugin install ai-design-slop-audit@ai-design-slop-audit
```

Inside Claude Code the same is `/plugin marketplace add R3app3r/ai-design-slop-audit`, then `/plugin install ai-design-slop-audit@ai-design-slop-audit`. Updates follow the version in `.claude-plugin/plugin.json`.

### As a plain CLI

```bash
git clone https://github.com/R3app3r/ai-design-slop-audit
python ai-design-slop-audit/scripts/slop_audit.py path/to/project
```

No packages to install. To get a `slop-audit` command instead, install it with pip from a release tag:

```bash
pip install "git+https://github.com/R3app3r/ai-design-slop-audit@v1.6.0"
slop-audit path/to/project
```

## Usage

```bash
python scripts/slop_audit.py .                         # Markdown report to stdout
python scripts/slop_audit.py src --format compact      # one line per finding, for an AI agent
python scripts/slop_audit.py src --format json         # machine-readable, all findings
python scripts/slop_audit.py src --format sarif -o slop.sarif  # for GitHub code scanning
python scripts/slop_audit.py . -o slop-report.md       # write to a file
python scripts/slop_audit.py . --min-severity medium   # skip low-severity rules
python scripts/slop_audit.py . --min-confidence medium # hide weak signals
python scripts/slop_audit.py . --ignore SLOP-12 --ignore "legacy/**,*.stories.tsx"
python scripts/slop_audit.py . --fail-on 8             # exit 1 if 8+ indicators have scored findings
python scripts/slop_audit.py . --config ci/slop.json   # use this config instead of .slop-audit.json
python scripts/slop_audit.py . --write-baseline slop-baseline.json  # record today's findings once
python scripts/slop_audit.py . --baseline slop-baseline.json --fail-on 1  # then fail only on new ones
python scripts/slop_audit.py --list-rules
```

| Option | Meaning |
| --- | --- |
| `<path>` | Project directory or a single file |
| `--format md\|compact\|json\|sarif` | Report format (default `md`). Compact: the same findings at about half the length, one line each, with every rule's advice once. SARIF 2.1.0: scored findings are errors (high-severity rules) or warnings, review findings are notes, waived findings are suppressed notes; info counts are left out |
| `-o, --output FILE` | Write the report to a file |
| `--min-severity low\|medium\|high` | Only run rules at or above this severity |
| `--min-confidence low\|medium\|high` | Only report findings at or above this confidence |
| `--ignore X` | Rule ID (`SLOP-12`) or path glob (`legacy/**`); repeatable or comma-separated |
| `--fail-on N` | Exit 1 when at least N indicators have **scored** findings; review and info items never count (0 = never fail, the default) |
| `--config FILE` | Project config to use (default: `.slop-audit.json` in the scanned folder or a parent, up to the repository root) |
| `--no-config` | Ignore any `.slop-audit.json` |
| `--write-baseline FILE` | Record every current finding (except info counts) in FILE and exit 0 |
| `--baseline FILE` | Waive the findings recorded in FILE (note `baseline`); new ones count as usual. A finding is matched by rule, file, its text and its occurrence in the file, so moving it to another line keeps it known. The report notes how many baseline entries are no longer found |
| `--max-per-rule N` | Unique findings listed per indicator in the Markdown report (default 8) |

Exit codes: `0` ok, `1` `--fail-on` threshold reached or a rule set to `error` has findings, `2` bad arguments, path or config.

Skipped automatically: `node_modules`, `.git` and other hidden directories, `dist`, `build`, `out`, `.next`-style output, `vendor`, `coverage`, `target`, virtualenvs, `*.min.*` and files that look minified, files over 1.5 MB.

In-source suppression: a comment containing `slop-ignore` (same or previous line), optionally with IDs, a reason and an expiry date, or `slop-ignore-file` in the first 2000 characters of a file:

```html
<!-- slop-ignore SLOP-05 reason:"licensed brand font" expires:2027-06-01 -->
```

With a reason the finding stays in the report as waived, with the reason. Without one it is dropped, as in earlier versions, and the summary counts how many were dropped that way. After the `expires` date the finding is reported again, with the date in its message.

Context-aware skips: matches that are legitimate where they sit are dropped and counted under "Skipped by context" in the report (`summary.skipped` in JSON). They include quotations and reviews (`<blockquote>`, `<q>`, `<cite>`, `itemprop="reviewBody"`), list items, table cells and footers, collapsed `<details>`, text whose `lang` differs from the page, names ending in an initial ("Zsófia S."), skeleton-loader keyframes, centring transforms (`-translate-x-1/2`), hidden toggles (`opacity-0 pointer-events-none`), and single-colour or hairline gradients.

### Working over SSH

Nothing needs a screen. The report goes to the terminal, or to the file you name with `-o`; nothing else is written. Run the `scp` line on your own computer:

```bash
python scripts/slop_audit.py src --format compact            # short, to read in the terminal
python scripts/slop_audit.py src --format json               # every finding, for scripts
python scripts/slop_audit.py src -o slop-report.md
scp me@server:project/slop-report.md .
```

## Reading the report

Every finding lands in one tier:

| Tier | What it holds | Scored |
| --- | --- | --- |
| **scored** | Specific signatures at medium or high confidence (a font name, a library, an exact pattern) | yes |
| **review** | Heuristic indicators and low-confidence matches: often right, never provable from code | no |
| **info** | Volume counts (SLOP-08 dividers, SLOP-09 palette size, SLOP-18 radii), one line per indicator | no |
| **waived** | Matches the project config (brand allowlist, an `ignore` entry or selector), a `slop-ignore` comment with a reason, or the baseline | no |

The verdict is `FINDINGS` when anything is scored, `INCOMPLETE` when only review items are left (not a pass until someone checks them) and `CLEAN` otherwise. The score (0-100) weights each indicator with scored findings by severity (1/2/3) and its best scored confidence (0.4/0.7/1.0). `legacy_score` in the JSON keeps the 1.2 formula, which counted every finding, for comparison.

The same snippet in many files counts once: the report shows `x7 in 7 file(s)` and the places. The JSON has `summary` (verdict, score, `by_tier`, `unique_findings`, `skipped`, `inline_waivers`, `baseline`, `notes`), `indicators` (status `TRIPPED`, `REVIEW`, `INFO`, `WAIVED` or `clean`, with counts per tier), `groups` (one per unique finding with its `locations`) and the flat `findings` list (each with its `tier`, a stable `fingerprint` and, if waived, a `note`).

## Project config

Put a `.slop-audit.json` at the project root (the script looks in the scanned folder and its parents up to the repository root), or pass `--config FILE`. Full example: [`examples/slop-audit.example.json`](examples/slop-audit.example.json).

```json
{
  "lang": ["en", "hu"],
  "brand": { "allow_colors": ["#f2ebd9"], "allow_fonts": ["Source Serif 4"] },
  "ignore": [
    { "rule": "SLOP-35", "path": "partials/header.html", "reason": "menu toggle", "expires": "2027-06-01" },
    { "rule": "SLOP-12", "selector": "details p", "reason": "user-submitted notes" }
  ],
  "ignore_selectors": ["[data-ugc]"],
  "levels": { "SLOP-08": "info", "SLOP-05": "error" },
  "lexicon": { "hu": { "filler": ["prémium minőség"] }, "en": { "courtesy": ["all set"] } }
}
```

| Key | Effect |
| --- | --- |
| `lang` | Language of text without a `lang` attribute (first entry). The English word lists skip text in other languages. |
| `brand.allow_colors` | Cream findings (SLOP-25) whose colours are all listed become `WAIVED (brand colour)`, not silent. |
| `brand.allow_fonts` | SLOP-05 and SLOP-19 findings naming a listed font are waived. |
| `ignore` | Waivers: any of `rule` (an ID, a list or `*`), `path` (glob), `selector`; plus `reason` and an optional `expires` (YYYY-MM-DD). An expired waiver stops applying and the report notes it. |
| `ignore_selectors` | Waive every rule inside these elements. Selectors: `tag`, `.class`, `#id`, `[attr]`, `[attr=value]`, combined (`div.note`) and separated by spaces for descendants (`details p`). |
| `levels` | Per rule: `off` (not run), `info`, `warn` (default) or `error` (always scored, and any finding makes the run exit 1). |
| `lexicon` | Word lists of the language-sensitive rules (SLOP-12, 32, 34, marked in `--list-rules`), per language code: `filler` (phrases, matched as written), `stop_words`, `abbreviations`, `courtesy` (two-word phrases that are not slop). They add to the built-in English lists. For SLOP-12, a language with its own `filler` list is judged in that language and one without is skipped; SLOP-32 and SLOP-34 stay English-only. |

Waived findings are listed in their own section with the reason, so the exceptions stay visible. A `slop-ignore` comment with a reason is listed there too; one without a reason drops the finding.

## Sample output

Excerpt from [`examples/sample-report.md`](examples/sample-report.md), generated from the synthetic fixture in `tests/fixtures/sloppy`:

```text
**Verdict: FINDINGS** (slop indicators found) | Slop score: 74/100 (0 = clean)

Indicators: 25 scored, 7 to review, of 35 checked | Findings: 96 (94 unique) | scored 65, review 21, info 10, waived 0

| ID | Indicator | Group | Severity | Status | Findings | Unique | Files | Top confidence |
| SLOP-01 | Tags / pills (heuristic) | Typography | medium | REVIEW | 1 | 1 | 1 | low |
| SLOP-05 | Instrument Serif | Typography | high | TRIPPED | 2 | 2 | 2 | high |
| SLOP-08 | Overusing dividers (heuristic) | Layout & containers | low | INFO | 4 | 4 | 2 | low |

### SLOP-06: Negative letter-spacing
MEDIUM | 2 finding(s), 2 unique | top confidence: high

- **Avoid:** Do not tighten tracking on headings or big numerals.
- **Do instead:** Use letter-spacing: 0 or slightly positive tracking; never tighten display type.
- `styles.css:11` [high] negative letter-spacing
  `h1, h2 { letter-spacing: -0.04em; }`
```

The clean fixture (`tests/fixtures/clean`) is `CLEAN`. The false-positive fixture (`tests/fixtures/false-positives`: quotations, scoring rules, names with initials, Hungarian notes, a loader, an underline gradient, a centred toggle) trips only SLOP-25, because its cream background is a brand choice; with `"brand": {"allow_colors": ["#f2ebd9", "#e8dfc6"]}` in the config it is `CLEAN` too.

## CI

### GitHub Action

The repository is a composite action. This fails the build when 6 or more indicators have scored findings at medium confidence or better, and puts the top of the report in the job summary:

```yaml
name: design-slop
on: [pull_request]
permissions:
  contents: read
jobs:
  slop-audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: R3app3r/ai-design-slop-audit@v1.6.0 # or pin the commit SHA of the tag
        with:
          path: src
          min-confidence: medium
          fail-on: "6"
          output: slop-report.md
      - name: Upload report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: slop-report
          path: slop-report.md
```

| Input | Default | Meaning |
| --- | --- | --- |
| `path` | `.` | Folder or file to scan |
| `fail-on` | `1` | Fail when at least this many indicators have scored findings (`0` never fails) |
| `min-confidence` / `min-severity` | `low` | Same as the CLI options |
| `config` | (auto) | Path to a `.slop-audit.json` |
| `ignore` | (none) | Comma-separated rule IDs or path globs |
| `baseline` | (none) | Baseline file from `--write-baseline`; only new findings count |
| `format` | `md` | `md`, `compact`, `json` or `sarif` |
| `output` | `slop-report.md` | Report file |
| `python-version` | `3.12` | Python to set up; empty uses the runner's |

Outputs: `report` (the file) and `exit-code` (`0`, `1` or `2`).

### Code scanning (SARIF)

Findings show up as annotations on the pull request and under Security > Code scanning. Uploading needs `security-events: write`, and on private repositories GitHub Advanced Security.

```yaml
permissions:
  contents: read
  security-events: write
steps:
  - uses: actions/checkout@v4
  - uses: R3app3r/ai-design-slop-audit@v1.6.0
    continue-on-error: true
    with:
      format: sarif
      output: slop.sarif
  - uses: github/codeql-action/upload-sarif@v3
    if: always()
    with:
      sarif_file: slop.sarif
      category: design-slop
```

### pre-commit

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/R3app3r/ai-design-slop-audit
    rev: v1.6.0
    hooks:
      - id: slop-audit
        # default args: [".", "--fail-on", "1", "--min-confidence", "medium"]
        args: ["src", "--fail-on", "3", "--min-confidence", "medium"]
```

The hook runs when a staged file is HTML, CSS, SCSS, Sass, Less, JS, TS, JSX, TSX, Vue, Svelte or PHP, and scans the whole path rather than only the staged files, because some indicators (cards, palette size) need the full picture.

### Releases

Versions follow `CHANGELOG.md`. A tag `vX.Y.Z` publishes a GitHub release with that version's changelog section, after CI checks that the tag, `SKILL.md`, the script and the plugin manifests all carry the same version.

## Adding or tuning rules

Rules are the `RULES` list in `scripts/slop_audit.py`. A rule is a regex table plus an optional check function:

```python
Rule("SLOP-36", "Example indicator", "Typography", "medium",
     "Do not do the thing.",                 # avoid
     "Do the better thing instead.",         # do instead
     pats=[
         P("css", r"some-property\s*:\s*bad", "high", "bad value in CSS"),
         P("tw", TW(r"bad-utility"), "medium", "bad utility class", min_count=2),
         P("copy", r"\bforbidden word\b", "low", "forbidden word in copy"),
     ],
     check=my_check_function,                # optional: def my_check_function(ctx, rule): ctx.emit(rule.id, offset, "medium", "message")
     heuristic=False)
```

- **Scopes** pick the text a regex runs on: `css` (stylesheets, `<style>`, inline styles, CSS-in-JS), `tw` (class attribute values, `@apply`, `clsx`/`cn` calls), `text` (visible template copy), `copy` (text plus JS string literals), `markup` (HTML/JSX without comments, scripts, styles), `script`, `raw`.
- `TW(...)` builds a Tailwind token matcher that understands variants like `md:hover:`.
- `min_count=N` reports only when a file has at least N matches (for "overused" indicators).
- `flt=` is an optional filter `(match, ctx, view) -> bool | confidence` to drop or re-grade a match.
- Check functions get `ctx` (`ctx.raw`, `ctx.css_text()`, `ctx.blocks()`, `ctx.class_spans()`, `ctx.view("markup")`, `ctx.emit(...)`).
- Context helpers for filters and checks: `ctx.in_quotation(off)`, `ctx.inside(off, ("li", "td"))`, `ctx.lang_code(off)`, `ctx.is_english(off)`, `ctx.foreign(off)`. Drop a match with `return ctx.skip("in a quotation")` so the report counts it.
- A rule built on English words sets `lang_sensitive=True` and takes its words from `LEXICON` (`ctx.cfg.lexicon`), so a project can extend them per language.
- The built-in rule IDs must stay `SLOP-01..35` (a test asserts it). Add the matching entry to `references/slop-indicators.md` and a case to `tests/`; for a false-positive fix, add the false case next to a true one in `FalsePositives`.

Run the tests with `python -m unittest discover -s tests -v`, and check the skill file with `python .github/scripts/validate_skill.py .` (CI runs both). Changes are listed in [CHANGELOG.md](CHANGELOG.md). Trigger evals for the skill description: [evals/README.md](evals/README.md). How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md).

## Limitations

- Static analysis only: no rendering, no computed styles, no JavaScript execution. A class can be defined in a stylesheet this script never sees.
- Regex and heuristics: expect false positives (legitimate mono code samples, skeleton loaders, sourced stats elsewhere) and false negatives (styles assembled at runtime, design tokens hidden in a build step).
- Heuristic-only indicators (SLOP-01, 07, 08, 09, 10, 11, 12, 18, 31) are weak by nature: they land in the review or info tier and never move the score.
- Config selectors match simple elements only (no `>`, `+`, `:not()`); a descendant selector checks that each part encloses the match, not their order.
- Copy checks use English word lists ("quiet", "real", the filler list). The filler, "real/truly", two-word and heading-overlap checks skip text marked with another `lang`; unmarked text is treated as English.
- Tailwind theme overrides are unknown: `tracking-tight` is reported at medium confidence because it is negative in the default theme only.
- Files over 1.5 MB and minified files are skipped.

## Reference

`references/slop-indicators.md` holds the full negative reference (Avoid / Detect / Do instead for every ID plus a compact checklist). It is also written to be pasted into design and coding tools as "avoid these" rules.

## Author

Marton Rozsas, marton.rozsas@gmail.com  
Feedback and issue reports are welcome.

## License

MIT, see [LICENSE](LICENSE). Provided as is, without warranty.
