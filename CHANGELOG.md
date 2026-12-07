# Changelog

## 1.3.0

- Tiers: **scored** (specific signatures at medium or high confidence), **review** (heuristic indicators, low confidence), **info** (SLOP-08, 09, 18 volume counts) and **waived**. The score and the verdict rest on scored findings only.
- Verdict: `FINDINGS`, `INCOMPLETE` (only review items left) or `CLEAN`.
- The same snippet in several files is one unique finding with all its locations (`groups` in JSON).
- Project config `.slop-audit.json` (found upward from the scanned path to the repository root, or `--config`, `--no-config`): `lang`, `brand.allow_colors`, `brand.allow_fonts`, `ignore` entries by rule, path glob or selector with a reason and an expiry date, `ignore_selectors`, and per-rule `levels` (`off`, `info`, `warn`, `error`).
- `--fail-on N` now counts indicators with scored findings; a rule at level `error` with findings exits 1. A bad config exits 2.
- JSON `summary` adds `verdict`, `legacy_score` (the 1.2 formula), `indicators_scored`, `indicators_review`, `unique_findings`, `by_tier`, `error_rules`, `notes`; each finding has a `tier` and, when waived, a `note`.

## 1.2.0

- Context-aware rules for known false positives: quotations and reviews, list items, table cells, footers, collapsed `<details>`, other-language text, names with an initial, loader keyframes, centring transforms, hidden toggles, single-colour and hairline gradients, percent case suffixes and scoring rules. Dropped matches are counted under "Skipped by context".
- The heading-overlap check keeps accented words whole and works beyond English.
- SKILL.md frontmatter is valid YAML; CI validates it.

## 1.1.0

- Fixed a hang on large pages. Four missed tells now caught: a pill with nested markup or a short label line above the headline, icon cards laid out by a plain CSS grid class, an arrow on every button, and stats whose only nearby link is a button (a plain link no longer counts as a source). Product names such as "Collection 24+" are no longer read as stats.
- CI on Python 3.9 to 3.14, Ubuntu and Windows.
