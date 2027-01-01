# Changelog

## 1.6.0

- `--format compact`: one line per finding and each rule's "Do instead" once, about half the length of the Markdown report, with the same findings. SKILL.md uses it, so an audit by an agent costs fewer tokens; `md` stays the default.
- README: a short note on working over SSH. The preview pictures are smaller.

## 1.5.3

- `.jsx` and `.tsx`: the copy inside a function component is read again. The text view blanked every `{...}` before looking for text, and a component's function body is a `{...}` too, so all of its headings and paragraphs vanished and SLOP-12, SLOP-32, SLOP-33 and the other copy rules found nothing. The text is now what sits between tags inside a JSX element, with `{expressions}` blanked one text node at a time, so `{list.length > 0 && <p>{n} matches</p>}` keeps "matches". TypeScript generics (`useState<string>`, `Map<K, V>`), comparisons (`a < b`) and code outside the markup are not read as copy. One known gap: a generic arrow function written `<T extends X>(...) =>` in a `.tsx` file still opens a tag. `.vue`, `.svelte` and `.astro` are unchanged.

## 1.5.2

False positives found by checking a real site's findings against its source:

- Copy in JavaScript: string literals inside `//` and `/* */` comments are no longer read as page copy, and an apostrophe in a comment ("TOW's") no longer opens a string that swallows the next line (SLOP-32, SLOP-33 and the other copy rules).
- SLOP-35: an IntersectionObserver whose callback only sets a flag or starts and pauses work (pause an animation off screen, start a carousel) is skipped; one that changes classes, styles, opacity or transforms is still a reveal.
- SLOP-02: a close button or other icon-only control, and anything positioned `absolute` or `fixed`, is not a pill above the headline.
- SLOP-22 and SLOP-34: multi-letter initials count as initials (Hungarian `Sz.`, `Gy.`, `Zs.`, `Cs.`, `Dzs.`, `Ny.`, `Ty.`, `Ly.`, and `Ch.`, `Th.`, `Sh.`), so "Gergely Sz." is a name, not a title with a period or a two-word sentence. Placeholders ending in an ellipsis ("Select set...") are not sentences.
- SLOP-33: "60 × 35mm" and "1920x1080" are dimensions, not multipliers; multipliers in table cells and definition lists are values; percentages inside CSS functions (`color-mix`, `rgba`, `calc`, gradients) are skipped; judging and jury wording marks a percentage as a rule, not a claim.

## 1.5.1

- A CSS rule now counts once for every element it styles in the same file, for the rules that need several matches (SLOP-03 italics, SLOP-18 radii, SLOP-10 cards and the other count-based checks). One `.card p { font-style: italic }` on three cards used to count once and pass. Stylesheets without markup, and selectors with pseudo-classes, sibling combinators or `*`, still count once.
- SLOP-10: a CSS rule with a border, a radius of 12 px or more and a background fill counts as a card, like the utility-class check already did; buttons, form fields, badges, pills, chips and tags are left out.

## 1.5.0

- Inline waivers take a reason and an expiry date: `slop-ignore SLOP-05 reason:"licensed brand font" expires:2027-06-01`. With a reason the finding stays in the report as waived; without one it is dropped as before and counted in the summary (`inline_waivers`, plus a note). After the date the finding is reported again with the date in its message. `slop-ignore-file` takes the same fields.
- Baselines for projects that cannot fix everything at once: `--write-baseline FILE` records the current findings, `--baseline FILE` waives them so only new ones count. Findings match by rule, file, text and occurrence, so a moved line stays known; the summary reports matched and no-longer-found entries. The Action has a `baseline` input.
- Every finding has a stable `fingerprint` (also used for SARIF `partialFingerprints`).
- The English word lists of SLOP-12, 32 and 34 are one lexicon, and a project can extend it per language under `lexicon` in `.slop-audit.json` (`filler`, `stop_words`, `abbreviations`, `courtesy`). A language with its own filler list is judged in that language; Hungarian stop words are built in for the heading-overlap check. `--list-rules` marks the language-sensitive rules.
- Trigger evals for the skill description (`evals/`, run with `.github/scripts/trigger_eval.py`; not part of CI because it calls the model), `CONTRIBUTING.md`, and issue templates for false positives and missed tells.

## 1.4.0

- `--format sarif` (SARIF 2.1.0) for GitHub code scanning and other SARIF viewers: scored findings are errors (high-severity rules) or warnings, review findings are notes, waived findings are notes with an external suppression and the waiver reason. Paths are relative to the working directory; each result has a stable fingerprint, so moved lines stay the same alert.
- GitHub Action (`action.yml`, composite): inputs `path`, `fail-on`, `min-confidence`, `min-severity`, `config`, `ignore`, `format`, `output`, `python-version`; outputs `report` and `exit-code`; the top of a Markdown report goes to the job summary.
- pre-commit hook (`.pre-commit-hooks.yaml`, id `slop-audit`) and `pyproject.toml`, so `pip install` gives a `slop-audit` command.
- Claude Code plugin: `.claude-plugin/plugin.json` and a one-plugin `marketplace.json`.
- One version everywhere (`SKILL.md`, the script, the plugin manifests, this file), checked in CI; a `vX.Y.Z` tag publishes a GitHub release with that version's notes. CI actions are pinned to commit SHAs, with read-only permissions and Dependabot updates.
- Fixed: on Windows, output redirected to `NUL` crashed on non-ASCII characters (it reports itself as a console).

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
