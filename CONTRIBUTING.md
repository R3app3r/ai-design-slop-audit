# Contributing

Thanks for helping. The most useful contributions are false-positive reports and missed tells, each with a short snippet that shows it.

## Report a false positive or a missed tell

Open an issue with the **False positive** template. Give the rule ID, a minimal HTML/CSS/JSX snippet that reproduces it, what you expected and the version (`python scripts/slop_audit.py --version`). Strip anything private from the snippet first.

## Change or add a rule

1. Read "How a rule works" below: rules are the `RULES` list in `scripts/slop_audit.py`, a regex table plus an optional check function.
2. Add a test next to the existing ones in `tests/test_slop_audit.py`. For a false-positive fix, add the false case next to a true one, so the fix cannot silently switch the rule off.
3. If the rule text changes, update its section in `references/slop-indicators.md`.
4. Words belong in the lexicon (`LEXICON` in the script, extendable per project), not in a regex, when a rule judges English copy.
5. Run `python -m unittest discover -s tests -v` and `python .github/scripts/validate_skill.py .`.

Keep it standard-library Python, 3.9 compatible, with no network access.

## How a rule works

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

## Versions and releases

One version lives in `SKILL.md` (`metadata.version`), `scripts/slop_audit.py` (`__version__`), `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and the top heading of `CHANGELOG.md`. `python .github/scripts/check_versions.py` checks they agree; CI runs it. A maintainer tags `vX.Y.Z` to publish a release.

## Description changes

The `description` in `SKILL.md` decides when an agent loads the skill. If you change it, run the trigger evals in `evals/` (see `evals/README.md`) and put the before and after numbers in the pull request.
