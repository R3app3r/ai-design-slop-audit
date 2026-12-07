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

![Before and after: a generic AI-styled landing page that trips 26 of 35 indicators, and the same page redesigned along the rules, which trips 0](examples/preview.png)

The same fictional product page twice, section for section, both audited by the script itself. **Before:** trend serif with one italic word, a pill and a pulsing dot above the headline, an uppercase mono eyebrow, cream gradient with a blurry glow, sparkle icons, coloured left borders, numbered cards, unsourced stats, "quiet" and "real" in the copy, two-word fragments and a fade-in on scroll. **After:** still a designed page, not a stripped one: a brand colour, one sans family at normal tracking, a heading that says what the product does, a real product surface (an invoice) instead of decoration, one figure with its source, and the features as an editorial list.

![Close-ups of the hero, buttons, numbers and features, before and after, each labelled with the indicators it tripped and the fix](examples/details.png)

The close-ups put each part side by side at the same zoom, with the indicators the script reported and the *Do instead* fix that replaced them.

A few tells on the before page still pass unflagged: the italic card text, the bordered cards and the large rounded corners. Those rules count CSS declarations, and here one CSS rule styles all three cards, so each counts once. That is why the agent still reviews the page by eye. Both pages are in [`examples/preview/`](examples/preview/): run `python scripts/slop_audit.py examples/preview/before.html` to see the full report.

- Single file: `scripts/slop_audit.py` (Python 3.9+, standard library only)
- Markdown or JSON report, per-indicator findings with `file:line`, snippet, confidence and fix guidance
- CI-friendly exit code (`--fail-on N`)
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

### As a plain CLI

```bash
git clone https://github.com/R3app3r/ai-design-slop-audit
python ai-design-slop-audit/scripts/slop_audit.py path/to/project
```

No packages to install.

## Usage

```bash
python scripts/slop_audit.py .                         # Markdown report to stdout
python scripts/slop_audit.py src --format json         # machine-readable, all findings
python scripts/slop_audit.py . -o slop-report.md       # write to a file
python scripts/slop_audit.py . --min-severity medium   # skip low-severity rules
python scripts/slop_audit.py . --min-confidence medium # hide weak signals
python scripts/slop_audit.py . --ignore SLOP-12 --ignore "legacy/**,*.stories.tsx"
python scripts/slop_audit.py . --fail-on 8             # exit 1 if 8+ indicators are tripped
python scripts/slop_audit.py --list-rules
```

| Option | Meaning |
| --- | --- |
| `<path>` | Project directory or a single file |
| `--format md\|json` | Report format (default `md`) |
| `-o, --output FILE` | Write the report to a file |
| `--min-severity low\|medium\|high` | Only run rules at or above this severity |
| `--min-confidence low\|medium\|high` | Only report findings at or above this confidence |
| `--ignore X` | Rule ID (`SLOP-12`) or path glob (`legacy/**`); repeatable or comma-separated |
| `--fail-on N` | Exit 1 when at least N indicators are tripped (0 = never fail, the default) |
| `--max-per-rule N` | Findings listed per indicator in the Markdown report (default 8) |

Exit codes: `0` ok, `1` `--fail-on` threshold reached, `2` bad arguments or path.

Skipped automatically: `node_modules`, `.git` and other hidden directories, `dist`, `build`, `out`, `.next`-style output, `vendor`, `coverage`, `target`, virtualenvs, `*.min.*` and files that look minified, files over 1.5 MB.

In-source suppression: a comment containing `slop-ignore` (same or previous line), optionally with IDs (`slop-ignore SLOP-24`), or `slop-ignore-file` in the first 2000 characters of a file.

Context-aware skips: matches that are legitimate where they sit are dropped and counted under "Skipped by context" in the report (`summary.skipped` in JSON). They include quotations and reviews (`<blockquote>`, `<q>`, `<cite>`, `itemprop="reviewBody"`), list items, table cells and footers, collapsed `<details>`, text whose `lang` differs from the page, names ending in an initial ("Zsófia S."), skeleton-loader keyframes, centring transforms (`-translate-x-1/2`), hidden toggles (`opacity-0 pointer-events-none`), and single-colour or hairline gradients.

## Sample output

Excerpt from [`examples/sample-report.md`](examples/sample-report.md), generated from the synthetic fixture in `tests/fixtures/sloppy`:

```text
**Indicators tripped: 35 / 35** | Findings: 96 | Slop score: 85/100 (0 = clean)

| ID | Indicator | Group | Severity | Status | Findings | Files | Top confidence |
| SLOP-02 | Pills above the headline | Layout & containers | high | TRIPPED | 2 | 2 | high |
| SLOP-05 | Instrument Serif | Typography | high | TRIPPED | 2 | 2 | high |
| SLOP-06 | Negative letter-spacing | Typography | medium | TRIPPED | 2 | 2 | high |

### SLOP-06: Negative letter-spacing
- **Avoid:** Do not tighten tracking on headings or big numerals.
- **Do instead:** Use letter-spacing: 0 or slightly positive tracking; never tighten display type.
- `styles.css:11` [high] negative letter-spacing
  `h1, h2 { letter-spacing: -0.04em; }`
```

The clean fixture (`tests/fixtures/clean`) trips 0 of 35. The false-positive fixture (`tests/fixtures/false-positives`: quotations, scoring rules, names with initials, Hungarian notes, a loader, an underline gradient, a centred toggle) trips only SLOP-25, because its cream background is a brand choice the script cannot know about.

The score weights each tripped indicator by severity (1/2/3) and its best confidence (0.4/0.7/1.0), normalised to 0-100.

## CI example

GitHub Actions, failing the build when 6 or more indicators are tripped at medium confidence or better:

```yaml
name: design-slop
on: [pull_request]
jobs:
  slop-audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Audit front-end source
        run: |
          python tools/ai-design-slop-audit/scripts/slop_audit.py src \
            --min-confidence medium --fail-on 6 -o slop-report.md
      - name: Upload report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: slop-report
          path: slop-report.md
```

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
- Context helpers for filters and checks: `ctx.in_quotation(off)`, `ctx.inside(off, ("li", "td"))`, `ctx.is_english(off)`, `ctx.foreign(off)`. Drop a match with `return ctx.skip("in a quotation")` so the report counts it.
- The built-in rule IDs must stay `SLOP-01..35` (a test asserts it). Add the matching entry to `references/slop-indicators.md` and a case to `tests/`; for a false-positive fix, add the false case next to a true one in `FalsePositives`.

Run the tests with `python -m unittest discover -s tests -v`, and check the skill file with `python .github/scripts/validate_skill.py .` (CI runs both).

## Limitations

- Static analysis only: no rendering, no computed styles, no JavaScript execution. A class can be defined in a stylesheet this script never sees.
- Regex and heuristics: expect false positives (legitimate mono code samples, skeleton loaders, sourced stats elsewhere) and false negatives (styles assembled at runtime, design tokens hidden in a build step).
- Heuristic-only indicators (SLOP-01, 07, 08, 09, 10, 11, 12, 18, 31) are weak by nature; use them as review prompts.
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
