# AI Design Slop Audit: guide

What the README leaves out. Run everything from the folder of this repository, or write the full path of the script.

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
| `--max-per-rule N` | Unique findings listed per indicator in the Markdown and compact reports (default 8) |

Exit codes: `0` ok, `1` `--fail-on` threshold reached or a rule set to `error` has findings, `2` bad arguments, path or config.

Skipped automatically: `node_modules`, `.git` and other hidden directories, `dist`, `build`, `out`, `.next`-style output, `vendor`, `coverage`, `target`, virtualenvs, `*.min.*` and files that look minified, files over 1.5 MB. The report does not list them.

In-source suppression: a comment containing `slop-ignore` (same or previous line), optionally with IDs, a reason and an expiry date, or `slop-ignore-file` in the first 2000 characters of a file:

```html
<!-- slop-ignore SLOP-05 reason:"licensed brand font" expires:2027-06-01 -->
```

With a reason the finding stays in the report as waived, with the reason. Without one it is dropped, and the summary counts how many were dropped that way. After the `expires` date the finding is reported again, with the date in its message.

Context-aware skips: matches that are legitimate where they sit are dropped and counted under "Skipped by context" in the report (`summary.skipped` in JSON). They include quotations and reviews (`<blockquote>`, `<q>`, `<cite>`, `itemprop="reviewBody"`), list items, table cells and footers, collapsed `<details>`, text whose `lang` differs from the page, names ending in an initial ("Zsófia S."), skeleton-loader keyframes, centring transforms (`-translate-x-1/2`), hidden toggles (`opacity-0 pointer-events-none`), and single-colour or hairline gradients.

### Working over SSH

Nothing needs a screen. The report goes to the terminal, or to the file you name with `-o`. Run the `scp` line on your own computer:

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
      - uses: actions/checkout@v7
      - uses: R3app3r/ai-design-slop-audit@v1.6.0 # or pin the commit SHA of the tag
        with:
          path: src
          min-confidence: medium
          fail-on: "6"
          output: slop-report.md
      - name: Upload report
        if: always()
        uses: actions/upload-artifact@v7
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
  - uses: actions/checkout@v7
  - uses: R3app3r/ai-design-slop-audit@v1.6.0
    continue-on-error: true
    with:
      format: sarif
      output: slop.sarif
  - uses: github/codeql-action/upload-sarif@v4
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

## Install as a command

```bash
pip install "git+https://github.com/R3app3r/ai-design-slop-audit@v1.6.0"
slop-audit path/to/project
```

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

## Limitations

- Static analysis only: no rendering, no computed styles, no JavaScript execution. A class can be defined in a stylesheet this script never sees.
- Regex and heuristics: expect false positives (legitimate mono code samples, skeleton loaders, sourced stats elsewhere) and false negatives (styles assembled at runtime, design tokens hidden in a build step).
- Heuristic-only indicators (SLOP-01, 07, 08, 09, 10, 11, 12, 18, 31) are weak by nature: they land in the review or info tier and never move the score.
- Config selectors match simple elements only (no `>`, `+`, `:not()`); a descendant selector checks that each part encloses the match, not their order.
- Copy checks use English word lists ("quiet", "real", the filler list). The filler, "real/truly", two-word and heading-overlap checks skip text marked with another `lang`; unmarked text is treated as English.
- Tailwind theme overrides are unknown: `tracking-tight` is reported at medium confidence because it is negative in the default theme only.
- Files over 1.5 MB and minified files are skipped without a line in the report.
