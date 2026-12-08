# Suggested upgrades

Collected on 2026-12-08 from a full run of v1.5.1 on a real 67-file site (Vite, Tailwind v4, plain JS, English and Hungarian). Every scored finding was checked by hand against the source, and the tool was timed and profiled. The false positives found in that run are fixed in 1.5.2. What follows is the rest, most important first.

## 1. Never skip a file silently

**Problem.** Files over 1.5 MB, and any file with one line over 5,000 characters or an average line over 600, are treated as minified and skipped. The report does not mention them. One inline base64 image (a 6 KB `data:` URI) is enough to drop a hand-written page, so a sloppy page can come back CLEAN and `--fail-on` passes in CI.

**Upgrade.**
- Count skipped files in the summary with the reason (`too_large`, `minified`, `binary`, `unreadable`) and list them in the Markdown report.
- Before the minified check, blank `data:` URIs, inline SVG paths and long base64 runs, so the check judges the code and not the embedded asset.
- Add `--max-file-bytes` and a config key for it.
- Let `--fail-on` treat a skipped file that would otherwise be scanned as a warning, or add `--fail-on-skipped`.

## 2. Make the JSON report usable by an agent

**Problem.** The Markdown report is small (29 KB, eight items per rule), but JSON and SARIF were 466 KB and 418 KB, roughly 120,000 tokens. SKILL.md tells the agent to use JSON "when you need every finding", which fills its context.

**Upgrade.**
- Filters for every format: `--rule SLOP-20,SLOP-33`, `--file "src/**"`, `--tier scored`.
- `--format json --summary-only` for the counts, score and verdict alone.
- In SKILL.md, tell the agent to read the Markdown first and pull JSON only for one rule or one file at a time.

## 3. `--write-baseline` should only write the baseline

**Problem.** It also prints the full Markdown report to stdout.

**Upgrade.** Print one line (`baseline written: N findings to FILE`) unless `--format` or `--output` is also given.

## 4. Catch capitals typed into the text, not only CSS capitals

**Problem.** SLOP-20 finds `text-transform: uppercase` and the `uppercase` utility. Text typed in capitals ("CLEAR FILTERS", "ORDER", "SZŰRŐK TÖRLÉSE" in an i18n file) is not flagged, so removing the CSS makes the finding go away while the page still shouts.

**Upgrade.**
- Flag visible text nodes and i18n string values that are all capitals and have at least two words or one word of five or more letters.
- Skip acronyms (two to four letters), and words listed in a new `brand.allow_words` config key (product names such as IKEA DETOLF, game abbreviations such as TOW).

## 5. Read the theme before judging letter-spacing (SLOP-06)

**Problem.** `tracking-tight` and `tracking-tighter` are flagged as negative letter-spacing because they are negative in default Tailwind. On this site the theme sets them positive (`--tracking-tight: 0.02em` in a Tailwind v4 `@theme` block), which accounted for 61 of the 151 scored findings.

**Upgrade.** Collect `--tracking-*` values from `@theme` blocks and `:root` in the scanned CSS, and from `tailwind.config.*` `letterSpacing`. Only flag the utility when its resolved value is negative, or when no theme value is found.

## 6. Treat internal pages as internal

**Problem.** An internal admin page produced 27 of the 151 scored findings. A config waiver handles it, but every project has to find and write that by hand.

**Upgrade.** Pages with `<meta name="robots" content="noindex">`, or paths behind common names (`admin`, `dashboard`, `internal`, `styleguide`), go to the review tier by default, with a summary note and a config switch to score them anyway.

## 7. Let a project document its real numbers

**Problem.** "700+ units" on this site is a real count from its own database, but SLOP-33 can only see that there is no source next to it.

**Upgrade.** A `facts` list in `.slop-audit.json`: `{ "text": "700+ units", "source": "count of the units table, checked 2026-12" }`. A matching claim is waived with that source as the reason, and the waiver can expire like the others so the number gets rechecked.

## 8. Sharper redundancy check (SLOP-12)

**Problem.** The review items compare a paragraph's words with the nearest heading. Short headings share a word or two with almost any paragraph, so the hits are weak.

**Upgrade.** Compare content words only (stop words removed), require a share of the paragraph's first sentence rather than any overlap, and also catch a kicker, heading and tagline that repeat each other.

## 9. Speed for large projects

**Measured.** 2.8 to 3.6 s and about 33 MB for 67 files; about 45 to 57 ms per file, growing in step with project size (1,200 files: 52 s, 76 MB). Nearly all the time is the 35 rules' patterns run over each file's views. This is fine for one site and slow for a monorepo.

**Upgrade.**
- Scan files in parallel (`--jobs N`, default the number of CPUs) with a process pool; findings are per file, so the merge is simple.
- Skip the copy rules for files that have no visible text or strings, and the CSS rules for files with no CSS.
- Stream JSON and SARIF output instead of building the whole document in memory.
