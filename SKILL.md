---
name: ai-design-slop-audit
description: >-
  Audit a web project's HTML, CSS, templates and components for 35 "AI design slop" indicators (SLOP-01..SLOP-35: trend serif fonts, pills above headlines, eyebrows, gradient/cream/glow backgrounds, sparkle icons, scroll-fade, filler copy, unsourced stats, and more) and propose fixes. Use when asked to review, critique, de-slop or CI-check a site or UI codebase, or before shipping generated front-end code.
license: MIT
metadata:
  author: Marton Rozsas
  version: "1.6.0"
---

# AI design slop audit

Static audit of front-end source for 35 recurring tells of generic AI-generated design. Rule text lives in `references/slop-indicators.md` (Avoid / Detect / Do instead per ID).

## When to run

- The user asks to audit, review, critique or "de-slop" a site, landing page or UI codebase.
- After you generate or heavily edit front-end code, before reporting it done.
- In CI, to stop regressions (`--fail-on`).

Do not run it on build output (`dist/`, `.next/`); audit the source. It never renders pages, so runtime-only content is invisible to it.

## Run

```bash
python scripts/slop_audit.py <path> --format compact [--min-severity low|medium|high] \
    [--min-confidence low|medium|high] [--ignore SLOP-12 --ignore "legacy/**"] [--fail-on N] [-o report.md] \
    [--baseline FILE | --write-baseline FILE]
```

- Python 3.9+, standard library only. `<path>` is a project directory or one file.
- Skips `node_modules`, `.git`, `dist`, `build`, `.next`, `vendor`, hidden dirs and minified files.
- `--fail-on N` exits 1 when at least N indicators have scored findings (default 0 = never fail). Exit 2 = bad path or config.
- A `.slop-audit.json` in the scanned folder or a parent is read automatically (`--config FILE`, `--no-config`). See `examples/slop-audit.example.json`.
- `--format compact` is the report for you: one line per finding, each rule's advice once, half the tokens of the default. Use `--format md` for a report a person will read, `json` when you need every finding, `sarif` for GitHub code scanning.
- `--list-rules` prints the rule table.
- A legacy project that cannot fix everything at once: `--write-baseline slop-baseline.json` once, then `--baseline slop-baseline.json` in CI, so only new findings count. Suggest it; do not write one without asking.
- SLOP-12, 32 and 34 use English word lists and skip text marked with another `lang`, unless `lexicon` in the config gives that language its own list.

## Read the report

1. The verdict comes first: `FINDINGS` (something is scored), `INCOMPLETE` (only review items; not a pass until you check them) or `CLEAN`. The score is 0 (clean) to 100 and counts scored findings only.
2. Tiers: **Findings** (scored, specific signatures) are what to fix. **Review** holds heuristic indicators and low-confidence matches: check each one by eye. **Info** lists volume counts (dividers, palette, radii) once per indicator. **Waived** matches the project config, with its reason.
3. A snippet repeated across files (shared header or footer) appears once as `xN in N file(s)`: fix it once, in the shared partial.
4. Confidence: `high` = specific signature (font name, library, exact pattern); `medium` = strong pattern with legitimate uses; `low` = weak signal for human review.
5. Notes under the summary flag expired waivers and waivers without a reason; mention them in your report back.

## Triage false positives

The script already skips matches whose context makes them legitimate: quotations and reviews, list items, table cells and footers, collapsed `<details>`, text marked with another `lang`, names ending in an initial, skeleton-loader keyframes, centring transforms, single-colour or hairline gradients. The report counts them under "Skipped by context"; check that list if a finding you expected is missing.

Open the file at each finding before acting. Typical remaining false positives:

- Counting rules (italics, dividers, mono, caps, radii, cards, dots) fire on volume. A few uses can be intentional; many cannot.
- `font-mono`, `uppercase`, `·` inside real code samples, data tables or legal text.
- `IntersectionObserver` for lazy-loading, `animate-pulse` for skeleton loaders, scrims built from `linear-gradient` over photos.
- Stats that are sourced in a place the script cannot see (footnote on another page).
- "real" in "real estate", "quiet" in a product that is literally about noise.

Silence a confirmed false positive with a comment `slop-ignore SLOP-NN reason:"why" expires:YYYY-MM-DD` on the same or previous line (with a reason it stays visible as waived; without one it is dropped and only counted; past the date it is reported again), `slop-ignore-file` near the top of a file, or `--ignore SLOP-NN` / `--ignore "path/**"`. Where comments cannot go (generated or saved HTML) or the exception is a project decision, propose a `.slop-audit.json` entry instead: a documented brand colour or font under `brand`, otherwise an `ignore` entry with `rule`, `path` or `selector`, a `reason` and an `expires` date. Ask the user before adding a waiver; do not silence an indicator just to pass.

## Propose fixes

For every confirmed finding, quote the indicator's **Do instead** line (after the `->` in the compact report, full text in `references/slop-indicators.md`) and make the concrete change:

- Remove, do not restyle: drop the pill, the eyebrow, the sparkle icon, the glow, the scroll-fade script, the pulse dot.
- Replace tokens, not one-offs: change the theme variable or Tailwind config once (tracking, radii, cream colour, font) instead of patching each use.
- Copy: delete "quiet", "real", filler phrases and two-word fragments; keep a stat only with a source and date, otherwise remove it.
- Re-run the script and confirm the count dropped; list what remains and why it was kept.

Report back: indicators tripped before/after, files changed, and anything left deliberately (with the reason).

## Extend

Rules are the `RULES` table in `scripts/slop_audit.py`: append `Rule(id, name, group, severity, avoid, instead, pats=[P(scope, regex, confidence, message)], check=fn)`. Update `references/slop-indicators.md` and the tests with it.
